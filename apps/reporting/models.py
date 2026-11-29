from django.db import models

from apps.core.models import TenantModel


class MonthlySummary(TenantModel):
    """Pre-computed profit and loss for one calendar month."""

    year_month = models.CharField(max_length=7)
    gross_income = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_profit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_estimate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-year_month']
        unique_together = ('tenant', 'year_month')

    def __str__(self):
        return f'{self.tenant.name} - {self.year_month}'


class ServiceMarginSummary(TenantModel):
    """Revenue, product cost and margin for one service in one month."""

    year_month = models.CharField(max_length=7)
    service_name = models.CharField(max_length=255)
    gross_revenue = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cost_of_goods = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    margin_percentage = models.FloatField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-year_month', '-gross_revenue']
        unique_together = ('tenant', 'year_month', 'service_name')

    def __str__(self):
        return f'{self.service_name} - {self.year_month}'


class ExpenseCategorySummary(TenantModel):
    """Expense totals grouped by HMRC category for one month."""

    year_month = models.CharField(max_length=7)
    category = models.CharField(max_length=100)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    transaction_count = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-year_month', '-total_amount']
        unique_together = ('tenant', 'year_month', 'category')

    def __str__(self):
        return f'{self.category} - {self.year_month}'


class WeeklyCashFlow(TenantModel):
    """Cash in and out for the week beginning on week_start (Monday)."""

    week_start = models.DateField()
    gross_income = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_cash_flow = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-week_start']
        unique_together = ('tenant', 'week_start')

    def __str__(self):
        return f'{self.tenant.name} - week of {self.week_start}'


class DailyCashFlow(TenantModel):
    """Cash in and out for one calendar day."""

    date = models.DateField()
    gross_income = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_expenses = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_cash_flow = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date']
        unique_together = ('tenant', 'date')

    def __str__(self):
        return f'{self.tenant.name} - {self.date}'


class TaxSetAsideTracker(TenantModel):
    """Money put aside for HMRC against each month's profit."""

    year_month = models.CharField(max_length=7)
    net_profit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0.20)
    tax_set_aside = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_settled = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-year_month']
        unique_together = ('tenant', 'year_month')

    def __str__(self):
        return f'{self.tenant.name} - {self.year_month} tax set-aside'
