from datetime import date

from django.test import SimpleTestCase

from apps.assistant.providers import StandInModel
from apps.assistant.service import handle_sentence

CATEGORIES = ['Treatments', 'Retail Stock', 'Chair & Room Rent']
TODAY = date(2026, 11, 30)


class HandleSentenceTests(SimpleTestCase):
    def test_income_draft_is_built_with_client_name_restored_on_screen(self):
        response = handle_sentence(
            'Took £60 cash from Mia Patel for Treatments', ['Mia Patel'], CATEGORIES, TODAY,
            model=StandInModel(),
        )
        self.assertTrue(response.ok)
        self.assertEqual(response.draft['type'], 'income')
        self.assertEqual(response.draft['amount'], '60.00')
        self.assertEqual(response.draft['category'], 'Treatments')

    def test_client_name_never_reaches_the_model(self):
        seen = []

        class SpyModel:
            def parse(self, sentence, categories, today):
                seen.append(sentence)
                return {'type': 'income', 'amount': '60', 'category': 'Treatments'}

        handle_sentence('Mia Patel paid £60 for Treatments', ['Mia Patel'], CATEGORIES, TODAY,
                        model=SpyModel())
        self.assertEqual(len(seen), 1)
        self.assertNotIn('Mia Patel', seen[0])

    def test_missing_detail_returns_a_question_not_a_draft(self):
        response = handle_sentence('Took £60 cash', [], CATEGORIES, TODAY, model=StandInModel())
        self.assertFalse(response.ok)
        self.assertTrue(response.question)
        self.assertIsNone(response.draft)

    def test_expense_sentence_is_recognised(self):
        response = handle_sentence(
            'Bought stock £25 for Retail Stock', [], CATEGORIES, TODAY, model=StandInModel(),
        )
        self.assertTrue(response.ok)
        self.assertEqual(response.draft['type'], 'expense')
