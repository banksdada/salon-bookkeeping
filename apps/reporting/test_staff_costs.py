from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.staff_costs import staff_cost_csv, staff_cost_rows
from apps.salon.models import Expense, Staff


def pay(tenant, staff, part, amount, on):
    return Expense.objects.create(tenant=tenant, staff=staff, staff_cost_part=part,
                                  category='Staff wages', amount=Decimal(amount), date=on)


class StaffCostRowsTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.priya = Staff.objects.create(tenant=self.tenant, name='Priya')
        self.sam = Staff.objects.create(tenant=self.tenant, name='Sam')
        pay(self.tenant, self.priya, 'WAGES', '1000.00', date(2026, 5, 28))
        pay(self.tenant, self.priya, 'EMPLOYER_NI', '138.20', date(2026, 5, 28))
        pay(self.tenant, self.priya, 'PENSION', '50.00', date(2026, 5, 28))
        pay(self.tenant, self.sam, 'WAGES', '800.00', date(2026, 6, 4))

    def test_one_row_per_person_per_month_split_by_cost(self):
        rows = {(r['staff'], r['month']): r for r in staff_cost_rows(self.tenant, '2026-27')['rows']}
        priya_may = rows[('Priya', '2026-05')]
        self.assertEqual((priya_may['wages'], priya_may['employer_ni'], priya_may['pension']),
                         (Decimal('1000.00'), Decimal('138.20'), Decimal('50.00')))
        self.assertEqual(priya_may['total'], Decimal('1188.20'))
        self.assertEqual(rows[('Sam', '2026-06')]['total'], Decimal('800.00'))

    def test_grand_total_covers_everyone(self):
        self.assertEqual(staff_cost_rows(self.tenant, '2026-27')['grand_total'], Decimal('1988.20'))

    def test_payday_on_5_april_belongs_to_the_previous_tax_year(self):
        pay(self.tenant, self.sam, 'WAGES', '40.00', date(2026, 4, 5))
        self.assertEqual(staff_cost_rows(self.tenant, '2026-27')['grand_total'], Decimal('1988.20'))
        self.assertEqual(staff_cost_rows(self.tenant, '2025-26')['grand_total'], Decimal('40.00'))

    def test_expenses_without_a_staff_member_are_left_out(self):
        Expense.objects.create(tenant=self.tenant, category='Rent', amount=Decimal('500.00'),
                               date=date(2026, 5, 1))
        self.assertEqual(staff_cost_rows(self.tenant, '2026-27')['grand_total'], Decimal('1988.20'))

    def test_another_salons_paydays_are_left_out(self):
        other_tenant, _ = make_account()
        other = Staff.objects.create(tenant=other_tenant, name='Other')
        pay(other_tenant, other, 'WAGES', '999.00', date(2026, 5, 1))
        self.assertEqual(staff_cost_rows(self.tenant, '2026-27')['grand_total'], Decimal('1988.20'))

    def test_csv_has_a_header_and_the_rows(self):
        text = staff_cost_csv(self.tenant, '2026-27')
        lines = text.strip().splitlines()
        self.assertEqual(lines[0], 'Staff,Month,Gross pay,Employer NI,Pension,Total')
        self.assertIn('Priya,2026-05,1000.00,138.20,50.00,1188.20', lines)
        self.assertEqual(lines[-1].split(',')[0], 'Total')


class StaffCostPageTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        priya = Staff.objects.create(tenant=self.tenant, name='Priya')
        pay(self.tenant, priya, 'WAGES', '1000.00', date(2026, 5, 28))

    def test_page_shows_the_rows_and_grand_total(self):
        response = self.client.get(reverse('reporting:staff_costs'), {'tax_year': '2026-27'})
        self.assertContains(response, 'Priya')
        self.assertContains(response, '£1000.00')

    def test_csv_download(self):
        response = self.client.get(reverse('reporting:staff_costs_csv'), {'tax_year': '2026-27'})
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertContains(response, 'Priya,2026-05,1000.00')
