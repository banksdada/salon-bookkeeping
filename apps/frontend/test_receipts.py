import shutil
import tempfile
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.salon.models import Expense

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class ReceiptTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def post_expense(self, name='receipt.pdf', content=b'%PDF-1.4 test', size=None):
        upload = SimpleUploadedFile(name, content)
        data = {'category': 'Equipment', 'amount': '45.00', 'date': '2026-11-20',
                'description': 'Scissors', 'receipt': upload}
        return self.client.post(reverse('frontend:expense_create'), data)

    def test_a_receipt_is_saved_with_the_expense(self):
        response = self.post_expense()
        self.assertEqual(response.status_code, 302)
        expense = Expense.objects.get(tenant=self.tenant)
        self.assertTrue(expense.receipt.name.endswith('.pdf'))
        self.assertIn(str(self.tenant.pk), expense.receipt.name)

    def test_an_expense_without_a_receipt_still_saves(self):
        self.client.post(reverse('frontend:expense_create'), {
            'category': 'Equipment', 'amount': '45.00', 'date': '2026-11-20', 'description': ''})
        self.assertFalse(Expense.objects.get(tenant=self.tenant).receipt)

    def test_a_file_that_is_not_a_receipt_type_is_refused(self):
        self.post_expense(name='virus.exe', content=b'MZ')
        self.assertFalse(Expense.objects.filter(tenant=self.tenant).exists())

    def test_a_file_over_5mb_is_refused(self):
        self.post_expense(name='big.pdf', content=b'%PDF' + b'0' * (5 * 1024 * 1024 + 1))
        self.assertFalse(Expense.objects.filter(tenant=self.tenant).exists())

    def test_own_receipt_can_be_viewed(self):
        self.post_expense()
        expense = Expense.objects.get(tenant=self.tenant)
        response = self.client.get(reverse('frontend:receipt', args=[expense.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertNotIn('attachment', response.get('Content-Disposition', ''))

    def test_another_salons_receipt_is_not_found(self):
        self.post_expense()
        expense = Expense.objects.get(tenant=self.tenant)
        other_tenant, other_user = make_account()
        self.client.force_login(other_user)
        response = self.client.get(reverse('frontend:receipt', args=[expense.pk]))
        self.assertEqual(response.status_code, 404)

    def test_an_expense_with_no_receipt_has_no_receipt_page(self):
        expense = Expense.objects.create(tenant=self.tenant, category='Equipment',
                                         amount=Decimal('5.00'), date=date(2026, 11, 20))
        response = self.client.get(reverse('frontend:receipt', args=[expense.pk]))
        self.assertEqual(response.status_code, 404)
