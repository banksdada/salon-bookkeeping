import logging
from decimal import Decimal

from django.db import transaction

from apps.reporting.models import (
    DailyCashFlow,
    ExpenseCategorySummary,
    MonthlySummary,
    ServiceMarginSummary,
    TaxSetAsideTracker,
    WeeklyCashFlow,
)
from apps.reporting.utils import (
    daily_totals,
    expense_categories,
    income_expense_totals,
    month_bounds,
    months_with_data,
    service_margins,
    weekly_totals,
)

logger = logging.getLogger(__name__)

DEFAULT_TAX_RATE = Decimal('0.20')


class BatchReportProcessor:
    """Rebuild a tenant's materialized report summaries. Safe to re-run."""

    def __init__(self, tenant, tax_rate=DEFAULT_TAX_RATE):
        self.tenant = tenant
        self.tax_rate = Decimal(tax_rate)

    def run(self):
        with transaction.atomic():
            for year_month in months_with_data(self.tenant):
                self.aggregate_monthly_summary(year_month)
                self.aggregate_service_margins(year_month)
                self.aggregate_expense_categories(year_month)
            self.update_cash_flow()
            self.update_tax_tracker()
        logger.info('Report batch completed for tenant %s', self.tenant.pk)

    def aggregate_monthly_summary(self, year_month):
        start, end = month_bounds(year_month)
        income, expenses = income_expense_totals(self.tenant, start, end)
        net = income - expenses
        MonthlySummary.objects.update_or_create(
            tenant=self.tenant,
            year_month=year_month,
            defaults={
                'gross_income': income,
                'total_expenses': expenses,
                'net_profit': net,
                'tax_estimate': net * self.tax_rate,
            },
        )

    def aggregate_service_margins(self, year_month):
        start, end = month_bounds(year_month)
        for service_name, revenue, cost, margin in service_margins(self.tenant, start, end):
            ServiceMarginSummary.objects.update_or_create(
                tenant=self.tenant,
                year_month=year_month,
                service_name=service_name,
                defaults={
                    'gross_revenue': revenue,
                    'cost_of_goods': cost,
                    'margin_percentage': margin,
                },
            )

    def aggregate_expense_categories(self, year_month):
        start, end = month_bounds(year_month)
        for category, total, count in expense_categories(self.tenant, start, end):
            ExpenseCategorySummary.objects.update_or_create(
                tenant=self.tenant,
                year_month=year_month,
                category=category,
                defaults={'total_amount': total, 'transaction_count': count},
            )

    def update_cash_flow(self):
        for day, (income, expenses) in daily_totals(self.tenant).items():
            DailyCashFlow.objects.update_or_create(
                tenant=self.tenant,
                date=day,
                defaults={
                    'gross_income': income,
                    'total_expenses': expenses,
                    'net_cash_flow': income - expenses,
                },
            )
        for week, (income, expenses) in weekly_totals(self.tenant).items():
            WeeklyCashFlow.objects.update_or_create(
                tenant=self.tenant,
                week_start=week,
                defaults={
                    'gross_income': income,
                    'total_expenses': expenses,
                    'net_cash_flow': income - expenses,
                },
            )

    def update_tax_tracker(self):
        summaries = MonthlySummary.objects.filter(tenant=self.tenant)
        for summary in summaries:
            TaxSetAsideTracker.objects.update_or_create(
                tenant=self.tenant,
                year_month=summary.year_month,
                defaults={
                    'net_profit': summary.net_profit,
                    'tax_rate': self.tax_rate,
                    'tax_set_aside': summary.net_profit * self.tax_rate,
                },
            )


def process_all_tenants(tax_rate=DEFAULT_TAX_RATE):
    from apps.tenants.models import Tenant

    processed = 0
    for tenant in Tenant.objects.filter(is_active=True):
        BatchReportProcessor(tenant, tax_rate=tax_rate).run()
        processed += 1
    return processed
