"""Dashboard totals, cached per salon. Cached until a transaction or expense changes."""
from decimal import Decimal

from django.core.cache import cache

from apps.reporting.tax import tax_totals, tax_year_for
from apps.salon.cache_version import version
from apps.salon.models import Expense, Transaction

CACHE_SECONDS = 600


def dashboard_totals(tenant, today):
    key = f'dashboard-totals:{tenant.pk}:{version(tenant.pk)}:{today.isoformat()}'
    return cache.get_or_set(key, lambda: _compute(tenant, today), CACHE_SECONDS)


def _compute(tenant, today):
    transactions = Transaction.objects.filter(tenant=tenant)
    total_income = sum((t.amount for t in transactions.filter(transaction_type='INCOME')), Decimal('0'))
    # Same rule as the profit and loss report: expense records (staff paydays, receipts)
    # plus expense transactions. Drawings are never counted here.
    total_expenses = sum((t.amount for t in transactions.filter(transaction_type='EXPENSE')), Decimal('0'))
    total_expenses += sum((e.amount for e in Expense.objects.filter(tenant=tenant)), Decimal('0'))
    current_year = tax_year_for(today)
    return {
        'total_income': total_income,
        'total_expenses': total_expenses,
        'net_profit': total_income - total_expenses,
        'tax_pot_year': current_year,
        'tax_pot': tax_totals(tenant, current_year),
    }
