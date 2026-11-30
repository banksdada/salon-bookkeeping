"""Everything a salon holds about its business, as one zip: a JSON file plus receipts."""
import io
import json
import os
import zipfile

from django.utils import timezone

from apps.salon.models import Expense, Service, ServiceGroup, Staff, Transaction


def _iso(value):
    return value.isoformat() if value else None


def build_export(tenant):
    transactions = Transaction.objects.filter(tenant=tenant).order_by('date', 'id')
    expenses = Expense.objects.filter(tenant=tenant).order_by('date', 'id')
    return {
        'salon': tenant.name,
        'exported_at': timezone.now().isoformat(),
        'transactions': [{
            'id': t.id, 'date': _iso(t.date), 'type': t.transaction_type, 'category': t.category,
            'category_note': t.category_note, 'amount': str(t.amount), 'description': t.description,
            'tax_year': t.tax_year, 'payment_method': t.payment_method,
        } for t in transactions],
        'expenses': [{
            'id': e.id, 'date': _iso(e.date), 'category': e.category, 'category_note': e.category_note,
            'amount': str(e.amount), 'description': e.description, 'staff_id': e.staff_id,
            'staff_cost_part': e.staff_cost_part, 'receipt_file': e.receipt.name if e.receipt else '',
        } for e in expenses],
        'staff': [{
            'id': s.id, 'name': s.name, 'role': s.role,
            'employment_type': s.employment_type, 'is_active': s.is_active,
        } for s in Staff.objects.filter(tenant=tenant)],
        'service_groups': [{'id': g.id, 'name': g.name, 'is_hidden': g.is_hidden}
                           for g in ServiceGroup.objects.filter(tenant=tenant)],
        'services': [{
            'id': s.id, 'name': s.name, 'price': str(s.price), 'deposit': str(s.deposit) if s.deposit is not None else None,
            'group_id': s.group_id, 'active': s.active,
        } for s in Service.objects.filter(tenant=tenant)],
    }


def export_zip(tenant):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('data.json', json.dumps(build_export(tenant), indent=2))
        for expense in Expense.objects.filter(tenant=tenant).exclude(receipt='').exclude(receipt=None):
            with expense.receipt.open('rb') as handle:
                archive.writestr(f'receipts/{expense.pk}_{os.path.basename(expense.receipt.name)}',
                                 handle.read())
    return buffer.getvalue()
