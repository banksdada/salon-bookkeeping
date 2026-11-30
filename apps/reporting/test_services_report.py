from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.services_report import services_csv, services_report
from apps.salon.models import Transaction, TransactionService

START, END = date(2026, 4, 6), date(2027, 4, 5)


def booking(tenant, user, amount, on, lines):
    txn = Transaction.objects.create(tenant=tenant, beautician=user, transaction_type='INCOME',
                                     category='Services', amount=Decimal(amount), date=on)
    for name, group, price in lines:
        TransactionService.objects.create(tenant=tenant, transaction=txn, service_name=name,
                                          group_name=group, price_charged=Decimal(price))
    return txn


class ServicesReportTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        booking(self.tenant, self.user, '100.00', date(2026, 5, 1),
                [('Lash full set', 'Lashes', '60.00'), ('Brow tint', 'Brows', '40.00')])
        booking(self.tenant, self.user, '60.00', date(2026, 6, 1),
                [('Lash full set', 'Lashes', '60.00')])

    def test_income_and_bookings_per_service(self):
        rows = {r['name']: r for r in services_report(self.tenant, START, END)['services']}
        self.assertEqual((rows['Lash full set']['bookings'], rows['Lash full set']['income']),
                         (2, Decimal('120.00')))
        self.assertEqual((rows['Brow tint']['bookings'], rows['Brow tint']['income']),
                         (1, Decimal('40.00')))

    def test_services_are_sorted_by_income(self):
        names = [r['name'] for r in services_report(self.tenant, START, END)['services']]
        self.assertEqual(names, ['Lash full set', 'Brow tint'])

    def test_group_totals(self):
        groups = {g['name']: g['income'] for g in services_report(self.tenant, START, END)['groups']}
        self.assertEqual(groups, {'Lashes': Decimal('120.00'), 'Brows': Decimal('40.00')})

    def test_income_without_service_lines_is_unassigned(self):
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='INCOME',
                                   category='Services', amount=Decimal('25.00'), date=date(2026, 7, 1))
        rows = {r['name']: r for r in services_report(self.tenant, START, END)['services']}
        self.assertEqual((rows['Unassigned']['bookings'], rows['Unassigned']['income']),
                         (1, Decimal('25.00')))

    def test_grand_total_includes_unassigned(self):
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='INCOME',
                                   category='Services', amount=Decimal('25.00'), date=date(2026, 7, 1))
        self.assertEqual(services_report(self.tenant, START, END)['grand_total'], Decimal('185.00'))

    def test_dates_outside_the_period_are_left_out(self):
        report = services_report(self.tenant, date(2026, 5, 1), date(2026, 5, 31))
        self.assertEqual(report['grand_total'], Decimal('100.00'))

    def test_deleted_bookings_are_left_out(self):
        Transaction.objects.get(tenant=self.tenant, date=date(2026, 5, 1)).delete()
        self.assertEqual(services_report(self.tenant, START, END)['grand_total'], Decimal('60.00'))

    def test_tax_entries_and_expenses_are_not_counted(self):
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='TAX_SET_ASIDE',
                                   category='', amount=Decimal('500.00'), date=date(2026, 7, 1),
                                   tax_year='2026-27')
        self.assertEqual(services_report(self.tenant, START, END)['grand_total'], Decimal('160.00'))

    def test_another_salons_bookings_are_left_out(self):
        other_tenant, other_user = make_account()
        booking(other_tenant, other_user, '999.00', date(2026, 5, 1), [('Facial', 'Facials', '999.00')])
        self.assertEqual(services_report(self.tenant, START, END)['grand_total'], Decimal('160.00'))

    def test_csv_has_a_header_and_the_rows(self):
        lines = services_csv(self.tenant, START, END).strip().splitlines()
        self.assertEqual(lines[0], 'Service,Group,Bookings,Income')
        self.assertIn('Lash full set,Lashes,2,120.00', lines)


class ServicesReportPageTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        booking(self.tenant, self.user, '120.00', date(2026, 5, 1),
                [('Lash full set', 'Lashes', '120.00')])

    def test_page_defaults_to_the_current_tax_year(self):
        response = self.client.get(reverse('reporting:services_report'))
        self.assertContains(response, 'Lash full set')
        self.assertContains(response, '£120.00')

    def test_page_takes_a_chosen_period(self):
        response = self.client.get(reverse('reporting:services_report'),
                                   {'start': '2026-06-01', 'end': '2026-06-30'})
        self.assertNotContains(response, 'Lash full set')

    def test_csv_download(self):
        response = self.client.get(reverse('reporting:services_report_csv'),
                                   {'start': '2026-04-06', 'end': '2027-04-05'})
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertContains(response, 'Lash full set,Lashes,1,120.00')
