"""Owner's drawings by month. Shown beside profit, never counted as an expense."""
from collections import defaultdict
from decimal import Decimal

from apps.salon.models import Transaction

ZERO = Decimal('0.00')


def drawings_by_month(tenant):
    totals = defaultdict(lambda: ZERO)
    for txn in Transaction.objects.filter(tenant=tenant, transaction_type='DRAWINGS'):
        totals[txn.date.strftime('%Y-%m')] += txn.amount
    return totals
