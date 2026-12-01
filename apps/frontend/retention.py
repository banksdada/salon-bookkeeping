"""Closed salons are purged seven years after the end of the tax year of their last record."""
from datetime import date

from django.utils import timezone

from apps.reporting.models import (
    DailyCashFlow, ExpenseCategorySummary, MonthlySummary, ServiceMarginSummary,
    TaxSetAsideTracker, WeeklyCashFlow,
)
from apps.reporting.tax import tax_year_bounds, tax_year_for
from apps.salon.models import (Bill, CalendarFeed, ClientInvoice, Expense, ImportedAppointment, Service,
                               ServiceGroup, Staff, Transaction, TransactionService)

SUMMARY_MODELS = (MonthlySummary, ServiceMarginSummary, ExpenseCategorySummary,
                  WeeklyCashFlow, DailyCashFlow, TaxSetAsideTracker)


def latest_record_date(tenant):
    dates = [
        Transaction.all_objects.filter(tenant=tenant).order_by('-date').values_list('date', flat=True).first(),
        Expense.objects.filter(tenant=tenant).order_by('-date').values_list('date', flat=True).first(),
    ]
    return max((d for d in dates if d), default=None)


def purge_date(latest):
    _, end = tax_year_bounds(tax_year_for(latest))
    return date(end.year + 7, end.month, end.day)


def is_due(tenant, today=None):
    if tenant.is_active:
        return False
    latest = latest_record_date(tenant)
    return latest is not None and (today or timezone.now().date()) > purge_date(latest)


def purge_tenant(tenant):
    ImportedAppointment.objects.filter(tenant=tenant).delete()  # appointments point at their income
    CalendarFeed.objects.filter(tenant=tenant).delete()
    ClientInvoice.objects.filter(tenant=tenant).delete()  # invoices point at their income, so go first
    Bill.objects.filter(tenant=tenant).delete()  # bills point at their expenses, so go first
    for expense in Expense.objects.filter(tenant=tenant):
        expense.delete()  # also removes the receipt file
    TransactionService.objects.filter(tenant=tenant).delete()
    Transaction.all_objects.filter(tenant=tenant).delete()
    Staff.objects.filter(tenant=tenant).delete()
    Service.objects.filter(tenant=tenant).delete()
    ServiceGroup.objects.filter(tenant=tenant).delete()
    for model in SUMMARY_MODELS:
        model.objects.filter(tenant=tenant).delete()
