"""Staff costs per person per month, for one tax year (6 April to 5 April)."""
import csv
import io
from collections import defaultdict
from decimal import Decimal

from apps.reporting.tax import tax_year_bounds
from apps.salon.models import Expense, StaffCostPart

ZERO = Decimal('0.00')
PARTS = (StaffCostPart.WAGES, StaffCostPart.EMPLOYER_NI, StaffCostPart.PENSION)


def staff_cost_rows(tenant, label):
    start, end = tax_year_bounds(label)
    buckets = defaultdict(lambda: {part: ZERO for part in PARTS})
    expenses = Expense.objects.filter(tenant=tenant, staff__isnull=False,
                                      date__range=(start, end)).select_related('staff')
    for expense in expenses:
        parts = buckets[(expense.staff.name, expense.date.strftime('%Y-%m'))]
        if expense.staff_cost_part in parts:
            parts[expense.staff_cost_part] += expense.amount
    rows = []
    for (name, month) in sorted(buckets):
        parts = buckets[(name, month)]
        rows.append({
            'staff': name, 'month': month,
            'wages': parts[StaffCostPart.WAGES],
            'employer_ni': parts[StaffCostPart.EMPLOYER_NI],
            'pension': parts[StaffCostPart.PENSION],
            'total': sum(parts.values(), ZERO),
        })
    return {'rows': rows, 'grand_total': sum((row['total'] for row in rows), ZERO)}


def staff_cost_csv(tenant, label):
    report = staff_cost_rows(tenant, label)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(['Staff', 'Month', 'Gross pay', 'Employer NI', 'Pension', 'Total'])
    for row in report['rows']:
        writer.writerow([row['staff'], row['month'], row['wages'], row['employer_ni'],
                         row['pension'], row['total']])
    writer.writerow(['Total', '', '', '', '', report['grand_total']])
    return buffer.getvalue()
