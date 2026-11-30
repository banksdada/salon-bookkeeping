from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.utils.html import escape
from django.urls import reverse

from apps.frontend.forms import ExpenseForm, TransactionForm
from apps.payments.test_access import make_account
from apps.reporting.utils import drawings_total, income_expense_totals
from apps.salon.expense_categories import EXPENSE_CATEGORIES
from apps.salon.models import Expense, Transaction
from apps.salon.services import calculate_totals

START, END = date(2026, 11, 1), date(2026, 11, 30)
TODAY = date(2026, 11, 20)


class ExpenseCategoryListTests(TestCase):
    def test_list_has_21_entries_with_other_last(self):
        self.assertEqual(len(EXPENSE_CATEGORIES), 21)
        self.assertEqual(EXPENSE_CATEGORIES[-1], 'Other')

    def test_named_categories_are_alphabetical(self):
        named = EXPENSE_CATEGORIES[:-1]
        self.assertEqual(named, sorted(named, key=str.lower))

    def test_staff_wages_is_in_the_list(self):
        self.assertIn('Staff wages', EXPENSE_CATEGORIES)


class TransactionFormExpenseTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()

    def _data(self, **overrides):
        data = {'amount': '25.00', 'transaction_type': 'EXPENSE', 'expense_category': 'Cleaning',
                'category': '', 'category_note': '', 'date': '2026-11-20', 'description': ''}
        data.update(overrides)
        return data

    def test_expense_needs_a_category_from_the_list(self):
        form = TransactionForm(data=self._data(expense_category='Made up'), tenant=self.tenant)
        self.assertFalse(form.is_valid())
        self.assertIn('expense_category', form.errors)

    def test_other_needs_a_description(self):
        form = TransactionForm(data=self._data(expense_category='Other'), tenant=self.tenant)
        self.assertFalse(form.is_valid())
        self.assertIn('category_note', form.errors)

    def test_other_with_description_saves_the_note(self):
        form = TransactionForm(data=self._data(expense_category='Other', category_note='Bin hire'),
                               tenant=self.tenant)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['category'], 'Other')
        self.assertEqual(form.cleaned_data['category_note'], 'Bin hire')

    def test_income_keeps_free_text_category_and_needs_it(self):
        form = TransactionForm(data=self._data(transaction_type='INCOME', expense_category=''),
                               tenant=self.tenant)
        self.assertFalse(form.is_valid())
        self.assertIn('category', form.errors)
        form = TransactionForm(data=self._data(transaction_type='INCOME', expense_category='',
                                               category='Treatments'), tenant=self.tenant)
        self.assertTrue(form.is_valid(), form.errors)

    def test_drawings_need_no_category(self):
        form = TransactionForm(data=self._data(transaction_type='DRAWINGS', expense_category=''),
                               tenant=self.tenant)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['category'], "Owner's drawings")


class ExpenseFormTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()

    def test_expense_page_category_must_be_from_the_list(self):
        form = ExpenseForm(data={'amount': '10', 'category': 'Made up', 'date': '2026-11-20',
                                 'description': ''}, tenant=self.tenant)
        self.assertFalse(form.is_valid())
        self.assertIn('category', form.errors)

    def test_expense_page_other_needs_a_description(self):
        form = ExpenseForm(data={'amount': '10', 'category': 'Other', 'category_note': '',
                                 'date': '2026-11-20', 'description': ''}, tenant=self.tenant)
        self.assertFalse(form.is_valid())
        self.assertIn('category_note', form.errors)


class ProfitAndDrawingsTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='INCOME',
                                   category='Treatments', amount=Decimal('100.00'), date=TODAY)
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='EXPENSE',
                                   category='Cleaning', amount=Decimal('30.00'), date=TODAY)
        Transaction.objects.create(tenant=self.tenant, beautician=self.user, transaction_type='DRAWINGS',
                                   category="Owner's drawings", amount=Decimal('50.00'), date=TODAY)
        Expense.objects.create(tenant=self.tenant, category='Cleaning', amount=Decimal('10.00'), date=TODAY)

    def test_expenses_entered_on_add_transaction_reduce_profit(self):
        income, expenses = income_expense_totals(self.tenant, START, END)
        self.assertEqual(income, Decimal('100.00'))
        self.assertEqual(expenses, Decimal('40.00'))

    def test_drawings_are_totalled_separately(self):
        self.assertEqual(drawings_total(self.tenant, START, END), Decimal('50.00'))

    def test_drawings_do_not_change_expenses_or_profit(self):
        income, expenses = income_expense_totals(self.tenant, START, END)
        self.assertEqual(income - expenses, Decimal('60.00'))

    def test_drawings_are_left_out_of_service_totals(self):
        result = calculate_totals(self.tenant, self.user, START, END)
        self.assertEqual(result['total'], Decimal('70.00'))
        self.assertNotIn("Owner's drawings", result['by_category'])


class AddTransactionPageTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_page_offers_owners_drawings_with_its_help_text(self):
        response = self.client.get(reverse('frontend:transaction_create'))
        self.assertContains(response, escape("Owner's drawings"))
        self.assertContains(response, "Money you take out for yourself. This isn't a business expense.")
