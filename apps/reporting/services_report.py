"""Income and bookings per service and per group, for a chosen period."""
import csv
import io
from collections import defaultdict
from decimal import Decimal

from apps.salon.models import Transaction, TransactionService

ZERO = Decimal('0.00')
UNASSIGNED = 'Unassigned'


def services_report(tenant, start, end):
    lines = TransactionService.objects.filter(
        tenant=tenant, transaction__transaction_type='INCOME', transaction__is_deleted=False,
        transaction__date__range=(start, end)).select_related('transaction')
    by_service = defaultdict(lambda: {'bookings': 0, 'income': ZERO})
    by_group = defaultdict(lambda: ZERO)
    for line in lines:
        bucket = by_service[(line.service_name, line.group_name)]
        bucket['bookings'] += 1
        bucket['income'] += line.price_charged
        by_group[line.group_name or 'No group'] += line.price_charged

    unassigned = Transaction.objects.filter(
        tenant=tenant, transaction_type='INCOME', date__range=(start, end),
        service_lines__isnull=True)
    unassigned_income = sum((t.amount for t in unassigned), ZERO)
    if unassigned.exists():
        by_service[(UNASSIGNED, '')] = {'bookings': unassigned.count(), 'income': unassigned_income}

    services = sorted(
        ({'name': name, 'group': group, 'bookings': v['bookings'], 'income': v['income']}
         for (name, group), v in by_service.items()),
        key=lambda row: (-row['income'], row['name']))
    groups = sorted(({'name': name, 'income': income} for name, income in by_group.items()),
                    key=lambda row: (-row['income'], row['name']))
    return {
        'services': services,
        'groups': groups,
        'grand_total': sum((row['income'] for row in services), ZERO),
    }


def services_csv(tenant, start, end):
    report = services_report(tenant, start, end)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(['Service', 'Group', 'Bookings', 'Income'])
    for row in report['services']:
        writer.writerow([row['name'], row['group'], row['bookings'], row['income']])
    writer.writerow(['Total', '', '', report['grand_total']])
    writer.writerow([])
    writer.writerow(['Group', 'Income'])
    for row in report['groups']:
        writer.writerow([row['name'], row['income']])
    return buffer.getvalue()
