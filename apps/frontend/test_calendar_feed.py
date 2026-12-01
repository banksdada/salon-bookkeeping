from datetime import date, datetime
from decimal import Decimal
from unittest import mock

from cryptography.fernet import Fernet
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.utils import income_expense_totals
from apps.salon.calendar_feed import parse_events
from apps.salon.models import CalendarFeed, ImportedAppointment, Service, Staff, Transaction, TransactionService

KEY = Fernet.generate_key().decode()
FEED_URL = 'https://calendar.example.com/feed/secret-token.ics'

ICS = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//test//EN
BEGIN:VEVENT
UID:appt-1@example
DTSTART;TZID=Europe/London:20261205T100000
DTEND;TZID=Europe/London:20261205T110000
SUMMARY:Private client name
END:VEVENT
BEGIN:VEVENT
UID:allday@example
DTSTART;VALUE=DATE:20261206
DTEND;VALUE=DATE:20261207
END:VEVENT
END:VCALENDAR
"""


@override_settings(CALENDAR_ENCRYPTION_KEY=KEY)
class CalendarFeedTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        self.amara = Staff.objects.create(tenant=self.tenant, name='Amara', role='Stylist', employment_type='EMPLOYED')
        self.bola = Staff.objects.create(tenant=self.tenant, name='Bola', role='Barber', employment_type='EMPLOYED')
        self.colour = Service.objects.create(tenant=self.tenant, name='Colour', price=Decimal('60.00'))

    def connect(self, staff, url=FEED_URL):
        return self.client.post(reverse('frontend:calendar_staff_connect', args=[staff.pk]),
                                {'name': f"{staff.name}'s bookings", 'feed_url': url})

    def test_parse_events_reads_times_and_skips_all_day_entries(self):
        self.assertEqual(parse_events(ICS), [{'uid': 'appt-1@example',
                                              'starts_at': datetime(2026, 12, 5, 10, 0),
                                              'ends_at': datetime(2026, 12, 5, 11, 0)}])

    def test_feed_link_must_be_https(self):
        self.connect(self.amara, url='http://calendar.example.com/feed.ics')
        self.assertFalse(CalendarFeed.objects.filter(tenant=self.tenant).exists())

    def test_feed_link_is_stored_encrypted(self):
        self.connect(self.amara)
        feed = CalendarFeed.objects.get(staff=self.amara)
        self.assertNotIn('secret-token', feed.feed_url_encrypted)
        self.assertEqual(feed.feed_url, FEED_URL)

    def test_connecting_twice_updates_the_same_feed(self):
        self.connect(self.amara)
        self.connect(self.amara, url='https://calendar.example.com/other.ics')
        self.assertEqual(CalendarFeed.objects.filter(staff=self.amara).count(), 1)

    @mock.patch('apps.frontend.calendar_views.fetch_ics', return_value=ICS)
    def test_each_person_gets_their_own_appointments_and_sync_does_not_duplicate(self, _fetch):
        self.connect(self.amara)
        self.connect(self.bola, url='https://calendar.example.com/bola.ics')
        for feed in CalendarFeed.objects.all():
            self.client.post(reverse('frontend:calendar_sync', args=[feed.pk]))
            self.client.post(reverse('frontend:calendar_sync', args=[feed.pk]))
        self.assertEqual(ImportedAppointment.objects.filter(staff=self.amara).count(), 1)
        self.assertEqual(ImportedAppointment.objects.filter(staff=self.bola).count(), 1)

    @mock.patch('apps.frontend.calendar_views.fetch_ics', side_effect=OSError(f'cannot reach {FEED_URL}'))
    def test_a_failed_sync_does_not_store_the_link(self, _fetch):
        self.connect(self.amara)
        feed = CalendarFeed.objects.get(staff=self.amara)
        self.client.post(reverse('frontend:calendar_sync', args=[feed.pk]))
        feed.refresh_from_db()
        self.assertTrue(feed.last_error)
        self.assertNotIn('secret-token', feed.last_error)

    def make_appointment(self, staff, uid, starts, tenant=None):
        feed = CalendarFeed.objects.get_or_create(tenant=tenant or self.tenant, staff=staff,
                                                  defaults={'name': 'x', 'feed_url_encrypted': 'x'})[0]
        return ImportedAppointment.objects.create(tenant=feed.tenant, feed=feed, staff=staff, uid=uid,
                                                  starts_at=starts, ends_at=starts.replace(hour=starts.hour + 1))

    def test_calendar_shows_each_persons_appointments_for_the_chosen_week(self):
        self.make_appointment(self.amara, 'a1', datetime(2026, 12, 7, 10, 0))
        self.make_appointment(self.bola, 'b1', datetime(2026, 12, 8, 14, 0))
        self.make_appointment(self.bola, 'b2', datetime(2026, 12, 20, 9, 0))
        response = self.client.get(reverse('frontend:calendar_view') + '?start=2026-12-07')
        self.assertContains(response, 'Amara')
        self.assertContains(response, 'Bola')
        self.assertContains(response, '14:00')
        self.assertNotContains(response, '09:00')

    def test_calendar_does_not_show_another_salons_appointments(self):
        other_tenant, _ = make_account()
        other_staff = Staff.objects.create(tenant=other_tenant, name='Other Person', employment_type='EMPLOYED')
        self.make_appointment(other_staff, 'o1', datetime(2026, 12, 7, 10, 0), tenant=other_tenant)
        response = self.client.get(reverse('frontend:calendar_view') + '?start=2026-12-07')
        self.assertNotContains(response, 'Other Person')

    def test_recording_needs_a_service(self):
        appt = self.make_appointment(self.amara, 'a1', datetime(2026, 12, 7, 10, 0))
        self.client.post(reverse('frontend:calendar_record', args=[appt.pk]),
                         {'amount': '60.00', 'date': '2026-12-07'})
        self.assertFalse(Transaction.objects.filter(tenant=self.tenant).exists())

    def test_recording_creates_one_income_with_the_service_and_staff(self):
        appt = self.make_appointment(self.amara, 'a1', datetime(2026, 12, 7, 10, 0))
        data = {'amount': '60.00', 'date': '2026-12-07', 'service': self.colour.pk}
        self.client.post(reverse('frontend:calendar_record', args=[appt.pk]), data)
        self.client.post(reverse('frontend:calendar_record', args=[appt.pk]), data)
        txn = Transaction.objects.get(tenant=self.tenant, transaction_type='INCOME')
        line = TransactionService.objects.get(transaction=txn)
        self.assertEqual((line.service_name, line.price_charged), ('Colour', Decimal('60.00')))
        self.assertIn('Amara', txn.description)

    def test_unrecorded_appointments_are_not_income(self):
        self.make_appointment(self.amara, 'a1', datetime(2026, 12, 7, 10, 0))
        income, _ = income_expense_totals(self.tenant, date(2026, 1, 1), date(2026, 12, 31))
        self.assertEqual(income, Decimal('0.00'))


class CalendarDayColourTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_each_day_card_has_its_own_colour(self):
        response = self.client.get(reverse('frontend:calendar_view') + '?start=2026-12-01')
        for index in range(7):
            self.assertContains(response, f'day-tint-{index}')
