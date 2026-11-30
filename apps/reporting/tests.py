from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.core.models import Profile
from apps.reporting.models import (
    DailyCashFlow,
    ExpenseCategorySummary,
    MonthlySummary,
    ServiceMarginSummary,
    TaxSetAsideTracker,
    WeeklyCashFlow,
)
from apps.reporting.tasks import BatchReportProcessor
from apps.salon.models import Expense, StockItem, Transaction
from apps.tenants.models import Tenant


class BatchReportTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Salon A', slug='salon-a')
        self.user = User.objects.create_user(username='owner', password='pw')
        Profile.objects.create(user=self.user, tenant=self.tenant)
        self.day = date(2026, 11, 29)

    def add_income(self, amount, category='Services', day=None):
        return Transaction.objects.create(
            tenant=self.tenant,
            beautician=self.user,
            transaction_type='INCOME',
            category=category,
            amount=amount,
            date=day or self.day,
        )

    def add_expense(self, amount, category='Materials', day=None):
        return Expense.objects.create(
            tenant=self.tenant, category=category, amount=amount, date=day or self.day
        )

    def test_batch_job_aggregates_transactions(self):
        self.add_income(Decimal('1000'))
        self.add_expense(Decimal('200'))

        BatchReportProcessor(self.tenant).run()

        summary = MonthlySummary.objects.get(tenant=self.tenant, year_month='2026-11')
        self.assertEqual(summary.gross_income, Decimal('1000'))
        self.assertEqual(summary.total_expenses, Decimal('200'))
        self.assertEqual(summary.net_profit, Decimal('800'))
        self.assertEqual(summary.tax_estimate, Decimal('160'))

    def test_batch_job_is_idempotent(self):
        self.add_income(Decimal('100'))
        self.add_expense(Decimal('25'))

        processor = BatchReportProcessor(self.tenant)
        processor.run()
        processor.run()

        self.assertEqual(MonthlySummary.objects.filter(tenant=self.tenant).count(), 1)
        self.assertEqual(DailyCashFlow.objects.filter(tenant=self.tenant).count(), 1)
        self.assertEqual(TaxSetAsideTracker.objects.filter(tenant=self.tenant).count(), 1)

    def test_batch_failure_rolls_back_and_rerun_is_not_doubled(self):
        from unittest.mock import patch

        self.add_income(Decimal('1000'))
        self.add_expense(Decimal('200'))
        BatchReportProcessor(self.tenant).run()

        self.add_income(Decimal('500'))  # new data that a failed run must not half-apply

        with patch.object(
            BatchReportProcessor,
            'aggregate_service_margins',
            side_effect=RuntimeError('simulated mid-batch failure'),
        ):
            with self.assertRaises(RuntimeError):
                BatchReportProcessor(self.tenant).run()

        # Monthly summary written before the failure must have been rolled back.
        summary = MonthlySummary.objects.get(tenant=self.tenant, year_month='2026-11')
        self.assertEqual(summary.gross_income, Decimal('1000'))
        self.assertEqual(summary.net_profit, Decimal('800'))

        BatchReportProcessor(self.tenant).run()

        summary = MonthlySummary.objects.get(tenant=self.tenant, year_month='2026-11')
        self.assertEqual(summary.gross_income, Decimal('1500'))
        self.assertEqual(summary.net_profit, Decimal('1300'))
        self.assertEqual(MonthlySummary.objects.filter(tenant=self.tenant).count(), 1)

    def test_multi_tenant_isolation(self):
        other = Tenant.objects.create(name='Salon B', slug='salon-b')
        self.add_income(Decimal('700'))
        Transaction.objects.create(
            tenant=other,
            beautician=self.user,
            transaction_type='INCOME',
            category='Services',
            amount=Decimal('999'),
            date=self.day,
        )

        BatchReportProcessor(self.tenant).run()

        self.assertEqual(MonthlySummary.objects.filter(tenant=other).count(), 0)
        self.assertEqual(
            MonthlySummary.objects.get(tenant=self.tenant).gross_income, Decimal('700')
        )

    def test_expense_categories_and_service_margins(self):
        oil = StockItem.objects.create(
            tenant=self.tenant, name='Oil', cost_per_unit=Decimal('2.00'),
            quantity_on_hand=Decimal('100'),
        )
        tx = self.add_income(Decimal('100'), category='Manicure')
        tx.stock_item = oil
        tx.quantity_used = Decimal('10')
        tx.save()
        self.add_expense(Decimal('20'), category='Materials')
        self.add_expense(Decimal('5'), category='Materials', day=self.day + timedelta(days=1))

        BatchReportProcessor(self.tenant).run()

        margin = ServiceMarginSummary.objects.get(
            tenant=self.tenant, service_name='Manicure'
        )
        self.assertEqual(margin.cost_of_goods, Decimal('20'))
        self.assertEqual(margin.margin_percentage, 80.0)
        category = ExpenseCategorySummary.objects.get(
            tenant=self.tenant, category='Materials'
        )
        self.assertEqual(category.total_amount, Decimal('25'))
        self.assertEqual(category.transaction_count, 2)

    def test_daily_and_weekly_cash_flow(self):
        self.add_income(Decimal('60'), day=date(2026, 11, 29))
        self.add_expense(Decimal('10'), day=date(2026, 11, 30))

        BatchReportProcessor(self.tenant).run()

        self.assertEqual(DailyCashFlow.objects.filter(tenant=self.tenant).count(), 2)
        self.assertEqual(WeeklyCashFlow.objects.filter(tenant=self.tenant).count(), 2)
        weekly = WeeklyCashFlow.objects.get(
            tenant=self.tenant, week_start=date(2026, 11, 23)
        )
        self.assertEqual(weekly.gross_income, Decimal('60'))
        self.assertEqual(weekly.net_cash_flow, Decimal('60'))
        following = WeeklyCashFlow.objects.get(
            tenant=self.tenant, week_start=date(2026, 11, 30)
        )
        self.assertEqual(following.total_expenses, Decimal('10'))
        self.assertEqual(following.net_cash_flow, Decimal('-10'))

    def test_tax_tracker_uses_configured_rate(self):
        self.add_income(Decimal('500'))
        self.add_expense(Decimal('100'))

        BatchReportProcessor(self.tenant, tax_rate=Decimal('0.25')).run()

        tracker = TaxSetAsideTracker.objects.get(tenant=self.tenant)
        self.assertEqual(tracker.net_profit, Decimal('400'))
        self.assertEqual(tracker.tax_set_aside, Decimal('100'))

    def test_large_dataset_keeps_sums_accurate(self):
        transactions = [
            Transaction(
                tenant=self.tenant,
                beautician=self.user,
                transaction_type='INCOME',
                category='Services',
                amount=Decimal('1.00'),
                date=self.day,
            )
            for _ in range(1000)
        ]
        Transaction.objects.bulk_create(transactions)

        BatchReportProcessor(self.tenant).run()

        summary = MonthlySummary.objects.get(tenant=self.tenant)
        self.assertEqual(summary.gross_income, Decimal('1000'))

    def test_data_freshness_after_rerun(self):
        self.add_income(Decimal('10'))
        processor = BatchReportProcessor(self.tenant)
        processor.run()
        first = MonthlySummary.objects.get().updated_at

        self.add_income(Decimal('5'))
        processor.run()
        second = MonthlySummary.objects.get().updated_at
        self.assertGreaterEqual(second, first)
        self.assertLessEqual(timezone.now() - second, timedelta(minutes=1))

    def test_management_command_rebuilds_one_tenant(self):
        self.add_income(Decimal('50'))
        call_command('batch_reports', tenant_id=self.tenant.pk)
        self.assertEqual(MonthlySummary.objects.filter(tenant=self.tenant).count(), 1)


class ReportViewTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Salon A', slug='salon-a')
        self.other = Tenant.objects.create(name='Salon B', slug='salon-b')
        self.user = User.objects.create_user(username='owner', password='pw')
        Profile.objects.create(user=self.user, tenant=self.tenant)
        self.client.force_login(self.user)

        MonthlySummary.objects.create(
            tenant=self.tenant, year_month='2026-11',
            gross_income=Decimal('100'), net_profit=Decimal('80'),
        )
        MonthlySummary.objects.create(
            tenant=self.other, year_month='2026-10',
            gross_income=Decimal('9999'), net_profit=Decimal('9999'),
        )
        TaxSetAsideTracker.objects.create(
            tenant=self.tenant, year_month='2026-11',
            tax_set_aside=Decimal('16'),
        )
        ServiceMarginSummary.objects.create(
            tenant=self.tenant, year_month='2026-11', service_name='Manicure',
            gross_revenue=Decimal('100'), margin_percentage=80.0,
        )
        DailyCashFlow.objects.create(
            tenant=self.tenant, date=date(2026, 11, 29), gross_income=Decimal('100')
        )
        WeeklyCashFlow.objects.create(
            tenant=self.tenant, week_start=date(2026, 11, 23), gross_income=Decimal('100')
        )

    def test_report_views_are_tenant_scoped(self):
        for name in ('dashboard', 'profit_loss', 'margins', 'tax_planning',
                     'cash_flow', 'performance'):
            response = self.client.get(reverse(f'reporting:{name}'))
            self.assertEqual(response.status_code, 200, name)
            content = response.content.decode()
            self.assertNotIn('9999', content, name)

    def test_profit_loss_json_has_chart_data(self):
        response = self.client.get(reverse('reporting:profit_loss') + '?format=json')
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload['months']), 1)
        self.assertEqual(payload['months'][0]['year_month'], '2026-11')
        self.assertEqual(payload['months'][0]['profit'], '80.00')

    def test_unauthenticated_user_is_redirected(self):
        self.client.logout()
        response = self.client.get(reverse('reporting:dashboard'))
        self.assertEqual(response.status_code, 302)
