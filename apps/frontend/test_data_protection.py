import io
import json
import os
import shutil
import tempfile
import zipfile
from datetime import date
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.reporting.models import MonthlySummary
from apps.salon.models import Expense, Staff, Transaction

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class DataProtectionTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def make_receipt_expense(self, tenant=None, user=None):
        expense = Expense.objects.create(tenant=tenant or self.tenant, category='Equipment',
                                         amount=Decimal('12.00'), date=date(2026, 11, 20))
        expense.receipt.save('receipt.pdf', ContentFile(b'%PDF-1.4 test'), save=True)
        return expense

    # Receipt files are removed with their expense
    def test_deleting_an_expense_removes_its_receipt_file(self):
        expense = self.make_receipt_expense()
        path = expense.receipt.path
        self.assertTrue(os.path.exists(path))
        expense.delete()
        self.assertFalse(os.path.exists(path))

    # Data export
    def test_export_is_a_zip_with_the_salon_data_and_receipts(self):
        expense = self.make_receipt_expense()
        Transaction.objects.create(tenant=self.tenant, beautician=self.user,
                                   transaction_type='INCOME', category='Services',
                                   amount=Decimal('40.00'), date=date(2026, 11, 20))
        Staff.objects.create(tenant=self.tenant, name='Priya')
        response = self.client.get(reverse('frontend:data_export'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/zip')
        archive = zipfile.ZipFile(io.BytesIO(response.content))
        data = json.loads(archive.read('data.json'))
        self.assertEqual(len(data['transactions']), 1)
        self.assertEqual(data['transactions'][0]['amount'], '40.00')
        self.assertEqual(data['staff'][0]['name'], 'Priya')
        self.assertEqual(len(data['expenses']), 1)
        receipt_names = [n for n in archive.namelist() if n.startswith('receipts/')]
        self.assertEqual(len(receipt_names), 1)
        self.assertEqual(archive.read(receipt_names[0]), b'%PDF-1.4 test')

    def test_export_contains_only_this_salons_data(self):
        other_tenant, other_user = make_account()
        Transaction.objects.create(tenant=other_tenant, beautician=other_user,
                                   transaction_type='INCOME', category='Services',
                                   amount=Decimal('999.00'), date=date(2026, 11, 20))
        response = self.client.get(reverse('frontend:data_export'))
        archive = zipfile.ZipFile(io.BytesIO(response.content))
        self.assertNotIn(b'999.00', archive.read('data.json'))

    def test_export_needs_a_login(self):
        self.client.logout()
        response = self.client.get(reverse('frontend:data_export'))
        self.assertEqual(response.status_code, 302)

    def test_settings_links_to_the_export(self):
        response = self.client.get(reverse('frontend:settings'))
        self.assertContains(response, reverse('frontend:data_export'))

    # Retention: closed salons are purged 7 years after the end of their last tax year
    def closed_salon_with_old_record(self, on=date(2018, 5, 10)):
        tenant, user = make_account()
        Transaction.objects.create(tenant=tenant, beautician=user, transaction_type='INCOME',
                                   category='Services', amount=Decimal('50.00'), date=on)
        expense = Expense.objects.create(tenant=tenant, category='Equipment',
                                         amount=Decimal('5.00'), date=on)
        expense.receipt.save('old.pdf', ContentFile(b'%PDF-old'), save=True)
        MonthlySummary.objects.create(tenant=tenant, year_month='2018-05', gross_income=50)
        tenant.is_active = False
        tenant.save(update_fields=['is_active'])
        return tenant, expense.receipt.path

    def test_dry_run_changes_nothing(self):
        tenant, path = self.closed_salon_with_old_record()
        call_command('apply_retention', stdout=io.StringIO())
        self.assertTrue(Transaction.all_objects.filter(tenant=tenant).exists())
        self.assertTrue(os.path.exists(path))

    def test_execute_purges_an_eligible_closed_salon(self):
        tenant, path = self.closed_salon_with_old_record()
        out = io.StringIO()
        call_command('apply_retention', '--execute', stdout=out)
        self.assertFalse(Transaction.all_objects.filter(tenant=tenant).exists())
        self.assertFalse(Expense.objects.filter(tenant=tenant).exists())
        self.assertFalse(MonthlySummary.objects.filter(tenant=tenant).exists())
        self.assertFalse(os.path.exists(path))

    def test_recent_closed_salon_is_kept(self):
        tenant, _ = self.closed_salon_with_old_record(on=date(2026, 5, 10))
        call_command('apply_retention', '--execute', stdout=io.StringIO())
        self.assertTrue(Transaction.all_objects.filter(tenant=tenant).exists())

    def test_active_salon_is_never_purged(self):
        tenant, user = make_account()
        Transaction.objects.create(tenant=tenant, beautician=user, transaction_type='INCOME',
                                   category='Services', amount=Decimal('50.00'), date=date(2018, 5, 10))
        call_command('apply_retention', '--execute', stdout=io.StringIO())
        self.assertTrue(Transaction.all_objects.filter(tenant=tenant).exists())
