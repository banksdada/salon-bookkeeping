import csv
from io import StringIO
from apps.salon.models import Transaction


def export_csv(tenant, beautician, start_date, end_date):
    """Export transactions to CSV for accountant"""
    transactions = Transaction.objects.filter(
        tenant=tenant,
        beautician=beautician,
        date__range=[start_date, end_date]
    ).order_by('date')

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Date', 'Category', 'Type', 'Description', 'Amount'])

    for txn in transactions:
        sign = '' if txn.transaction_type == 'INCOME' else '-'
        writer.writerow([
            txn.date,
            txn.category,
            txn.transaction_type,
            txn.description,
            f"{sign}{txn.amount}"
        ])

    return output.getvalue().encode('utf-8')
