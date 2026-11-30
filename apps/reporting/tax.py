"""Tax set-aside and HMRC payments. These never count as income or expenses."""
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from apps.reporting.tasks import DEFAULT_TAX_RATE
from apps.reporting.utils import income_expense_totals
from apps.salon.models import Transaction

TAX_TYPES = ('TAX_SET_ASIDE', 'TAX_PAID_HMRC')
ZERO = Decimal('0.00')


def tax_year_for(day):
    """The tax year a date falls in: 6 April to 5 April, labelled like 2026-27."""
    start_year = day.year if (day.month, day.day) >= (4, 6) else day.year - 1
    return label_for(start_year)


def label_for(start_year):
    return f'{start_year}-{str(start_year + 1)[-2:]}'


def tax_year_bounds(label):
    start_year = int(label[:4])
    return date(start_year, 4, 6), date(start_year + 1, 4, 5)


def tax_year_choices(today=None):
    current = int(tax_year_for(today or timezone.now().date())[:4])
    return [(label_for(year), label_for(year)) for year in range(current + 1, current - 6, -1)]


def _entries(tenant, label):
    return Transaction.objects.filter(tenant=tenant, tax_year=label, transaction_type__in=TAX_TYPES)


def _sum_of(tenant, label, kind):
    return sum((tx.amount for tx in _entries(tenant, label) if tx.transaction_type == kind), ZERO)


def tax_totals(tenant, label):
    start, end = tax_year_bounds(label)
    income, expenses = income_expense_totals(tenant, start, end)
    profit = income - expenses
    suggested = (max(profit, ZERO) * DEFAULT_TAX_RATE).quantize(Decimal('0.01'), ROUND_HALF_UP)
    set_aside = _sum_of(tenant, label, 'TAX_SET_ASIDE')
    return {
        'profit': profit,
        'suggested': suggested,
        'set_aside': set_aside,
        'paid': _sum_of(tenant, label, 'TAX_PAID_HMRC'),
        'still_to_set_aside': max(suggested - set_aside, ZERO),
    }


def tax_entries(tenant, label):
    return _entries(tenant, label).order_by('-date', '-id')


def _split_by(entries, key):
    buckets = defaultdict(lambda: {'set_aside': ZERO, 'paid': ZERO})
    for tx in entries:
        name = 'set_aside' if tx.transaction_type == 'TAX_SET_ASIDE' else 'paid'
        buckets[key(tx)][name] += tx.amount
    return dict(buckets)


def tax_months(tenant, label):
    """Set-aside and HMRC payments by calendar month, oldest first."""
    buckets = _split_by(_entries(tenant, label), lambda tx: tx.date.strftime('%Y-%m'))
    return sorted(((month, totals) for month, totals in buckets.items()))


def tax_year_summaries(tenant):
    """Set-aside and HMRC payments by tax year, newest first."""
    buckets = _split_by(
        Transaction.objects.filter(tenant=tenant, transaction_type__in=TAX_TYPES),
        lambda tx: tx.tax_year,
    )
    return sorted(((year, totals) for year, totals in buckets.items() if year), reverse=True)
