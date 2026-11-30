from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.salon.models import Expense, HMRCCategory, Transaction
from apps.salon.utils import create_default_hmrc_categories


class CategorySuggestionTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        create_default_hmrc_categories(self.tenant)
        HMRCCategory.objects.create(tenant=self.tenant, name='Mine Only')
        self.other_tenant, _ = make_account()
        HMRCCategory.objects.create(tenant=self.other_tenant, name='Other Salon Secret')
        self.client.force_login(self.user)

    def _check_datalist(self, url_name):
        response = self.client.get(reverse(url_name))
        html = response.content.decode()
        self.assertRegex(html, r'<input[^>]*name="category"[^>]*type="text"|<input[^>]*type="text"[^>]*name="category"')
        self.assertRegex(html, r'<input[^>]*name="category"[^>]*list="category-suggestions"')
        self.assertIn('<datalist id="category-suggestions">', html)
        for name in ['Materials', 'Travel', 'Mine Only']:
            self.assertContains(response, f'<option value="{name}">')
        return response

    def test_transaction_category_offers_datalist(self):
        self._check_datalist('frontend:transaction_create')

    def test_expense_category_is_a_dropdown_of_the_fixed_list(self):
        response = self.client.get(reverse('frontend:expense_create'))
        self.assertContains(response, 'name="category"')
        self.assertContains(response, '<option value="Retail stock">')
        self.assertNotContains(response, '<datalist')

    def test_phone_and_internet_is_escaped(self):
        response = self.client.get(reverse('frontend:expense_create'))
        self.assertContains(response, '<option value="Phone, internet &amp; software">')

    def test_free_text_transaction_category_saved(self):
        response = self.client.post(reverse('frontend:transaction_create'), {
            'transaction_type': 'INCOME', 'category': 'Bridal Trials',
            'amount': '50', 'date': '2026-11-29', 'description': 'x'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Transaction.objects.filter(
            tenant=self.tenant, category='Bridal Trials').exists())

    def test_expense_category_must_come_from_the_list(self):
        response = self.client.post(reverse('frontend:expense_create'), {
            'category': 'Fairy Dust', 'amount': '5', 'date': '2026-11-29', 'description': 'x'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.filter(tenant=self.tenant, category='Fairy Dust').exists())

    def test_listed_expense_category_saved(self):
        response = self.client.post(reverse('frontend:expense_create'), {
            'category': 'Cleaning', 'amount': '5', 'date': '2026-11-29', 'description': 'x'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Expense.objects.filter(tenant=self.tenant, category='Cleaning').exists())

    def test_only_own_salon_names_suggested(self):
        for name in ('frontend:transaction_create', 'frontend:expense_create'):
            response = self.client.get(reverse(name))
            self.assertNotContains(response, 'Other Salon Secret')
