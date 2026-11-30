from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Sum

from apps.salon.models import Expense, Transaction

ZERO = Decimal('0.00')


def month_bounds(year_month):
    year, month = (int(part) for part in year_month.split('-'))
    start = date(year, month, 1)
    next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, next_month - timedelta(days=1)


def months_with_data(tenant):
    months = set()
    for tx_date in Transaction.objects.filter(tenant=tenant).values_list('date', flat=True):
        months.add(tx_date.strftime('%Y-%m'))
    for tx_date in Expense.objects.filter(tenant=tenant).values_list('date', flat=True):
        months.add(tx_date.strftime('%Y-%m'))
    return sorted(months)


def income_expense_totals(tenant, start, end):
    income = Transaction.objects.filter(
        tenant=tenant, transaction_type='INCOME', date__range=[start, end]
    ).aggregate(total=Sum('amount'))['total'] or ZERO
    expenses = Expense.objects.filter(
        tenant=tenant, date__range=[start, end]
    ).aggregate(total=Sum('amount'))['total'] or ZERO
    expenses += Transaction.objects.filter(
        tenant=tenant, transaction_type='EXPENSE', date__range=[start, end]
    ).aggregate(total=Sum('amount'))['total'] or ZERO
    return income, expenses


def drawings_total(tenant, start, end):
    """Owner's drawings. Shown separately: never an expense, never reduces profit."""
    return Transaction.objects.filter(
        tenant=tenant, transaction_type='DRAWINGS', date__range=[start, end]
    ).aggregate(total=Sum('amount'))['total'] or ZERO


def daily_totals(tenant):
    totals = defaultdict(lambda: [ZERO, ZERO])
    for tx in Transaction.objects.filter(tenant=tenant, transaction_type='INCOME'):
        totals[tx.date][0] += tx.amount
    for expense in Expense.objects.filter(tenant=tenant):
        totals[expense.date][1] += expense.amount
    for tx in Transaction.objects.filter(tenant=tenant, transaction_type='EXPENSE'):
        totals[tx.date][1] += tx.amount
    return dict(totals)


def week_start(day):
    return day - timedelta(days=day.weekday())


def weekly_totals(tenant):
    totals = defaultdict(lambda: [ZERO, ZERO])
    for day, (income, expenses) in daily_totals(tenant).items():
        bucket = totals[week_start(day)]
        bucket[0] += income
        bucket[1] += expenses
    return dict(totals)


def service_margins(tenant, start, end):
    revenue = defaultdict(lambda: ZERO)
    costs = defaultdict(lambda: ZERO)
    transactions = Transaction.objects.filter(
        tenant=tenant, transaction_type='INCOME', date__range=[start, end]
    ).select_related('stock_item')
    for tx in transactions:
        revenue[tx.category] += tx.amount
        if tx.stock_item and tx.quantity_used:
            costs[tx.category] += tx.quantity_used * tx.stock_item.cost_per_unit

    results = []
    for category, gross in revenue.items():
        cost = costs.get(category, ZERO)
        margin = float((gross - cost) / gross * 100) if gross else 0.0
        results.append((category, gross, cost, round(margin, 2)))
    return results


def expense_categories(tenant, start, end):
    totals = defaultdict(lambda: ZERO)
    counts = defaultdict(int)
    querysets = [
        Expense.objects.filter(tenant=tenant, date__range=[start, end]),
        Transaction.objects.filter(tenant=tenant, transaction_type='EXPENSE', date__range=[start, end]),
    ]
    for queryset in querysets:
        for row in queryset.values('category').annotate(total=Sum('amount'), n=Count('id')):
            totals[row['category']] += row['total'] or ZERO
            counts[row['category']] += row['n']
    return [(name, totals[name], counts[name]) for name in totals]
