from django.test import SimpleTestCase

from apps.frontend.forms import ExpenseForm, TransactionForm


def base(kind, **overrides):
    data = {'amount': '10.00', 'category': 'Services', 'date': '2026-11-30', 'description': 'x'}
    if kind == 'transaction':
        data['transaction_type'] = 'income'
    data.update(overrides)
    return data


class RequiredFieldTests(SimpleTestCase):
    cases = [(TransactionForm, 'transaction'), (ExpenseForm, 'expense')]

    def test_empty_amount_is_rejected(self):
        for form_cls, kind in self.cases:
            with self.subTest(form=form_cls.__name__):
                form = form_cls(data=base(kind, amount=''))
                self.assertFalse(form.is_valid())
                self.assertIn('amount', form.errors)

    def test_missing_date_is_rejected(self):
        for form_cls, kind in self.cases:
            with self.subTest(form=form_cls.__name__):
                form = form_cls(data=base(kind, date=''))
                self.assertFalse(form.is_valid())
                self.assertIn('date', form.errors)

    def test_blank_category_is_rejected(self):
        for form_cls, kind in self.cases:
            with self.subTest(form=form_cls.__name__):
                form = form_cls(data=base(kind, category=''))
                self.assertFalse(form.is_valid())
                self.assertIn('category', form.errors)
