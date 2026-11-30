from datetime import date
from django.test import SimpleTestCase

from apps.assistant.drafts import validate_draft

CATEGORIES = ['Retail Stock', 'Treatments', 'Chair & Room Rent']
TODAY = date(2026, 11, 30)


class ValidateDraftTests(SimpleTestCase):
    def test_valid_draft_is_accepted(self):
        result = validate_draft(
            {'type': 'income', 'amount': '60.00', 'category': 'Treatments', 'description': 'cut'},
            CATEGORIES, TODAY,
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.draft['amount'], '60.00')
        self.assertEqual(result.draft['date'], TODAY)

    def test_unknown_type_is_refused(self):
        result = validate_draft({'type': 'bonus', 'amount': '5'}, CATEGORIES, TODAY)
        self.assertFalse(result.ok)
        self.assertIn('income', result.question)

    def test_negative_or_zero_amount_is_refused(self):
        for amount in ('-5', '0', 'abc', '1.234'):
            result = validate_draft({'type': 'expense', 'amount': amount}, CATEGORIES, TODAY)
            self.assertFalse(result.ok, amount)

    def test_category_not_in_salon_list_asks_user_to_pick(self):
        result = validate_draft(
            {'type': 'expense', 'amount': '20', 'category': 'Yachts'}, CATEGORIES, TODAY,
        )
        self.assertFalse(result.ok)
        self.assertIn('category', result.question)

    def test_missing_category_asks_rather_than_guesses(self):
        result = validate_draft({'type': 'expense', 'amount': '20'}, CATEGORIES, TODAY)
        self.assertFalse(result.ok)
        self.assertIn('category', result.question)

    def test_future_date_is_refused(self):
        result = validate_draft(
            {'type': 'income', 'amount': '10', 'category': 'Treatments', 'date': '2026-12-25'},
            CATEGORIES, TODAY,
        )
        self.assertFalse(result.ok)
        self.assertIn('date', result.question)
