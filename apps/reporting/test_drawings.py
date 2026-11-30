from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.drawings import drawings_by_month
from apps.reporting.models import MonthlySummary
from apps.salon.models import Transaction


def make_drawing(tenant, user, amount, on):
    return Transaction.objects.create(tenant=tenant, beautician=user, transaction_type='DRAWINGS',
                                      category="Owner's drawings", amount=Decimal(amount), date=on)


class DrawingsByMonthTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        make_drawing(self.tenant, self.user, '200.00', date(2026, 11, 3))
        make_drawing(self.tenant, self.user, '50.00', date(2026, 11, 20))
        make_drawing(self.tenant, self.user, '80.00', date(2026, 10, 9))

    def test_drawings_are_totalled_by_month(self):
        totals = drawings_by_month(self.tenant)
        self.assertEqual(totals['2026-11'], Decimal('250.00'))
        self.assertEqual(totals['2026-10'], Decimal('80.00'))

    def test_deleted_drawings_are_left_out(self):
        Transaction.objects.get(tenant=self.tenant, date=date(2026, 11, 20)).delete()
        self.assertEqual(drawings_by_month(self.tenant)['2026-11'], Decimal('200.00'))

    def test_another_salons_drawings_are_left_out(self):
        other_tenant, other_user = make_account()
        make_drawing(other_tenant, other_user, '999.00', date(2026, 11, 3))
        self.assertEqual(drawings_by_month(self.tenant)['2026-11'], Decimal('200.00') + Decimal('50.00'))


class ProfitLossDrawingsTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        MonthlySummary.objects.create(tenant=self.tenant, year_month='2026-11',
                                      gross_income=Decimal('900.00'), total_expenses=Decimal('400.00'),
                                      net_profit=Decimal('500.00'), tax_estimate=Decimal('100.00'))
        make_drawing(self.tenant, self.user, '200.00', date(2026, 11, 3))

    def test_drawings_show_in_their_own_column(self):
        response = self.client.get(reverse('reporting:profit_loss'))
        self.assertContains(response, "Owner's drawings (not an expense)")
        self.assertContains(response, '£200.00')

    def test_net_profit_is_unchanged_by_drawings(self):
        response = self.client.get(reverse('reporting:profit_loss'))
        self.assertContains(response, '£500.00')
        self.assertNotContains(response, '£300.00')
