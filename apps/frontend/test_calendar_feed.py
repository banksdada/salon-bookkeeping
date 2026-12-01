from datetime import datetime
from decimal import Decimal
from unittest import mock

from cryptography.fernet import Fernet
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.utils import income_expense_totals
from apps.salon.calendar_feed import parse_events
from apps.salon.models import CalendarFeed, ImportedAppointment, Transaction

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

    def test_parse_events_reads_times_and_skips_all_day_entries(self):
        events = parse_events(ICS)
        self.assertEqual(events, [{'uid': 'appt-1@example',
                                   'starts_at': datetime(2026, 12, 5, 10, 0),
                                   'ends_at': datetime(2026, 12, 5, 11, 0)}])

    def test_feed_link_must_be_https(self):
        self.client.post(reverse('frontend:calendar_settings'),
                         {'name': 'Bookings', 'feed_url': 'http://calendar.example.com/feed.ics'})
        self.assertFalse(CalendarFeed.objects.filter(tenant=self.tenant).exists())

    def test_feed_link_is_stored_encrypted(self):
        self.client.post(reverse('frontend:calendar_settings'), {'name': 'Bookings', 'feed_url': FEED_URL})
        feed = CalendarFeed.objects.get(tenant=self.tenant)
        self.assertNotIn('secret-token', feed.feed_url_encrypted)
        self.assertEqual(feed.feed_url, FEED_URL)

    @mock.patch('apps.frontend.calendar_views.fetch_ics', return_value=ICS)
    def test_sync_creates_appointments_once(self, _fetch):
        self.client.post(reverse('frontend:calendar_settings'), {'name': 'Bookings', 'feed_url': FEED_URL})
        self.client.post(reverse('frontend:calendar_sync'))
        self.client.post(reverse('frontend:calendar_sync'))
        self.assertEqual(ImportedAppointment.objects.filter(tenant=self.tenant).count(), 1)

    @mock.patch('apps.frontend.calendar_views.fetch_ics', side_effect=OSError('feed unreachable'))
    def test_a_failed_sync_is_recorded_on_the_feed(self, _fetch):
        self.client.post(reverse('frontend:calendar_settings'), {'name': 'Bookings', 'feed_url': FEED_URL})
        self.client.post(reverse('frontend:calendar_sync'))
        feed = CalendarFeed.objects.get(tenant=self.tenant)
        self.assertTrue(feed.last_error)
        self.assertNotIn('secret-token', feed.last_error)

    @mock.patch('apps.frontend.calendar_views.fetch_ics', return_value=ICS)
    def test_recording_an_appointment_creates_one_income_entry(self, _fetch):
        self.client.post(reverse('frontend:calendar_settings'), {'name': 'Bookings', 'feed_url': FEED_URL})
        self.client.post(reverse('frontend:calendar_sync'))
        appt = ImportedAppointment.objects.get(tenant=self.tenant)
        self.client.post(reverse('frontend:calendar_record', args=[appt.pk]),
                         {'amount': '45.00', 'date': '2026-12-05'})
        self.client.post(reverse('frontend:calendar_record', args=[appt.pk]),
                         {'amount': '45.00', 'date': '2026-12-05'})
        income = Transaction.objects.filter(tenant=self.tenant, transaction_type='INCOME')
        self.assertEqual(income.count(), 1)
        self.assertEqual(income.get().amount, Decimal('45.00'))

    @mock.patch('apps.frontend.calendar_views.fetch_ics', return_value=ICS)
    def test_unpriced_appointments_are_not_counted_as_income(self, _fetch):
        self.client.post(reverse('frontend:calendar_settings'), {'name': 'Bookings', 'feed_url': FEED_URL})
        self.client.post(reverse('frontend:calendar_sync'))
        income, _ = income_expense_totals(self.tenant, datetime(2026, 1, 1).date(), datetime(2026, 12, 31).date())
        self.assertEqual(income, Decimal('0.00'))

    @mock.patch('apps.frontend.calendar_views.fetch_ics', return_value=ICS)
    def test_another_salons_appointments_are_not_shown(self, _fetch):
        other_tenant, other_user = make_account()
        other_feed = CalendarFeed.objects.create(tenant=other_tenant, name='Other',
                                                 feed_url_encrypted='x')
        ImportedAppointment.objects.create(tenant=other_tenant, feed=other_feed, uid='other@example',
                                           starts_at=datetime(2026, 12, 5, 9, 0),
                                           ends_at=datetime(2026, 12, 5, 9, 30))
        response = self.client.get(reverse('frontend:calendar_appointments'))
        self.assertNotContains(response, '09:00')
