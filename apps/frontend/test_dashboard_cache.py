from datetime import date
from decimal import Decimal
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.frontend import dashboard_totals as module
from apps.frontend.dashboard_totals import dashboard_totals
from apps.payments.test_access import make_account
from apps.reporting.utils import income_expense_totals
from apps.salon.models import Expense, Transaction

TODAY = date(2026, 11, 30)


class DashboardTotalsCacheTests(TestCase):
    def setUp(self):
        cache.clear()
        self.tenant, self.user = make_account()

    def income(self, amount, tenant=None, user=None):
        return Transaction.objects.create(
            tenant=tenant or self.tenant, beautician=user or self.user, transaction_type='INCOME',
            category='Services', amount=Decimal(amount), date=TODAY)

    def test_second_read_is_served_from_the_cache(self):
        self.income('100.00')
        with mock.patch.object(module, 'tax_totals', wraps=module.tax_totals) as tax:
            first = dashboard_totals(self.tenant, TODAY)
            second = dashboard_totals(self.tenant, TODAY)
        self.assertEqual(first, second)
        self.assertEqual(tax.call_count, 1)

    def test_a_new_income_entry_refreshes_the_totals(self):
        self.income('100.00')
        dashboard_totals(self.tenant, TODAY)
        self.income('50.00')
        self.assertEqual(dashboard_totals(self.tenant, TODAY)['total_income'], Decimal('150.00'))

    def test_a_new_expense_refreshes_the_totals(self):
        dashboard_totals(self.tenant, TODAY)
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='EXPENSE',
                                   category='Rent', amount=Decimal('30.00'), date=TODAY)
        self.assertEqual(dashboard_totals(self.tenant, TODAY)['total_expenses'], Decimal('30.00'))

    def test_a_new_expense_record_refreshes_the_tax_figures(self):
        dashboard_totals(self.tenant, TODAY)
        Expense.objects.create(tenant=self.tenant, category='Rent', amount=Decimal('30.00'), date=TODAY)
        self.assertEqual(dashboard_totals(self.tenant, TODAY)['tax_pot']['profit'], Decimal('-30.00'))

    def test_a_deleted_entry_refreshes_the_totals(self):
        entry = self.income('100.00')
        dashboard_totals(self.tenant, TODAY)
        entry.delete()
        self.assertEqual(dashboard_totals(self.tenant, TODAY)['total_income'], Decimal('0.00'))

    def test_another_salons_change_does_not_clear_this_salons_cache(self):
        self.income('100.00')
        dashboard_totals(self.tenant, TODAY)
        other_tenant, other_user = make_account()
        self.income('999.00', tenant=other_tenant, user=other_user)
        with mock.patch.object(module, 'tax_totals', wraps=module.tax_totals) as tax:
            dashboard_totals(self.tenant, TODAY)
        self.assertEqual(tax.call_count, 0)

    def test_the_dashboard_page_shows_a_new_entry_straight_away(self):
        self.client.force_login(self.user)
        self.client.get(reverse('frontend:dashboard'))
        self.income('75.00')
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertContains(response, '£75.00')


class DashboardExpenseScopeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.tenant, self.user = make_account()

    def test_expense_records_are_counted_in_total_expenses(self):
        Expense.objects.create(tenant=self.tenant, category='Staff wages', amount=Decimal('200.00'), date=TODAY)
        self.assertEqual(dashboard_totals(self.tenant, TODAY)['total_expenses'], Decimal('200.00'))

    def test_expense_records_and_expense_transactions_are_both_counted(self):
        Expense.objects.create(tenant=self.tenant, category='Rent', amount=Decimal('200.00'), date=TODAY)
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='EXPENSE',
                                   category='Rent', amount=Decimal('50.00'), date=TODAY)
        self.assertEqual(dashboard_totals(self.tenant, TODAY)['total_expenses'], Decimal('250.00'))

    def test_net_profit_takes_expense_records_into_account(self):
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='INCOME',
                                   category='Services', amount=Decimal('500.00'), date=TODAY)
        Expense.objects.create(tenant=self.tenant, category='Staff wages', amount=Decimal('200.00'), date=TODAY)
        self.assertEqual(dashboard_totals(self.tenant, TODAY)['net_profit'], Decimal('300.00'))

    def test_dashboard_expenses_match_the_profit_and_loss_figures(self):
        Expense.objects.create(tenant=self.tenant, category='Rent', amount=Decimal('200.00'), date=TODAY)
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='EXPENSE',
                                   category='Rent', amount=Decimal('50.00'), date=TODAY)
        _, expenses = income_expense_totals(self.tenant, date(2000, 1, 1), date(2100, 1, 1))
        self.assertEqual(dashboard_totals(self.tenant, TODAY)['total_expenses'], expenses)

    def test_a_new_expense_record_refreshes_total_expenses(self):
        dashboard_totals(self.tenant, TODAY)
        Expense.objects.create(tenant=self.tenant, category='Rent', amount=Decimal('30.00'), date=TODAY)
        self.assertEqual(dashboard_totals(self.tenant, TODAY)['total_expenses'], Decimal('30.00'))
