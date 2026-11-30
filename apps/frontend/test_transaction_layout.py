from django.test import TestCase
from django.urls import reverse

from apps.frontend.forms import ExpenseForm, TransactionForm
from apps.payments.test_access import make_account


class FormLayoutTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_labels_have_no_colon(self):
        form = TransactionForm(tenant=self.tenant)
        self.assertEqual(form['amount'].label_tag(), '<label for="id_amount">Amount</label>')
        self.assertNotIn(':</label>', str(form['amount'].label_tag()))

    def test_transaction_type_is_tap_buttons_without_placeholder(self):
        form = TransactionForm(tenant=self.tenant)
        values = [v for v, _ in form.fields['transaction_type'].choices]
        self.assertNotIn('', values)
        self.assertEqual(values, ['INCOME', 'EXPENSE', 'DEPOSIT', 'REFUND', 'DRAWINGS', 'TAX_SET_ASIDE', 'TAX_PAID_HMRC'])

    def test_create_page_has_no_dash_placeholder_and_uses_narrow_column(self):
        response = self.client.get(reverse('frontend:transaction_create'))
        self.assertNotContains(response, '---------')
        self.assertContains(response, 'Choose a type')
        self.assertContains(response, 'form-narrow')

    def test_expense_create_page_uses_narrow_column_and_no_colons(self):
        response = self.client.get(reverse('frontend:expense_create'))
        self.assertContains(response, 'form-narrow')
        self.assertNotContains(response, 'Amount:')
