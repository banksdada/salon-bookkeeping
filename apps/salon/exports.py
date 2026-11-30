import csv
from io import StringIO, BytesIO
from apps.salon.models import Transaction
from apps.salon.services import calculate_totals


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
        # Tax entries and drawings are not money out, so they get no minus sign.
        not_money_out = ('INCOME', 'TAX_SET_ASIDE', 'TAX_PAID_HMRC', 'DRAWINGS')
        sign = '' if txn.transaction_type in not_money_out else '-'
        writer.writerow([
            txn.date,
            txn.category,
            txn.transaction_type,
            txn.description,
            f"{sign}{txn.amount}"
        ])

    return output.getvalue().encode('utf-8')


def export_pdf(tenant, beautician, start_date, end_date):
    """Export transactions to PDF with summary"""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.units import inch
        from reportlab.lib import colors
    except ImportError:
        return b'PDF export requires reportlab package'

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    elements = []

    styles = getSampleStyleSheet()
    title = Paragraph(f"Income & Expense Report<br/>{start_date} to {end_date}", styles['Title'])
    elements.append(title)
    elements.append(Spacer(1, 0.3 * inch))

    totals = calculate_totals(tenant, beautician, start_date, end_date)
    summary_data = [
        ['Metric', 'Amount'],
        ['Total Income', f"£{totals['income']}"],
        ['Total Expenses', f"£{totals['expenses']}"],
        ['Net', f"£{totals['total']}"]
    ]
    summary_table = Table(summary_data)
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 14),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
    ]))
    elements.append(summary_table)

    doc.build(elements)
    return buffer.getvalue()
