from datetime import date

from django.test import SimpleTestCase

from apps.assistant.minimise import minimise
from apps.assistant.service import handle_sentence

CATEGORIES = ['Treatments', 'Retail Stock', 'Chair & Room Rent']
TODAY = date(2026, 11, 30)


class MinimiseTests(SimpleTestCase):
    def test_amount_date_and_client_become_placeholders(self):
        result = minimise('Took £60 for Treatments from Mia Patel on 2026-11-29', ['Mia Patel'], CATEGORIES)
        self.assertEqual(result.text, 'took [AMOUNT] for treatments from [client 1] on [DATE]')
        self.assertEqual(result.amount, '60')
        self.assertEqual(result.date, '2026-11-29')

    def test_free_text_that_is_not_vocabulary_is_dropped(self):
        result = minimise('Took £60 for Treatments, she is allergic to nickel', [], CATEGORIES)
        self.assertNotIn('allergic', result.text)
        self.assertNotIn('nickel', result.text)

    def test_category_words_are_kept_even_when_they_include_symbols(self):
        result = minimise('Paid £40 for Chair & Room Rent', [], CATEGORIES)
        self.assertIn('chair room rent', result.text)

    def test_no_amount_gives_no_amount(self):
        result = minimise('Took cash for Treatments', [], CATEGORIES)
        self.assertEqual(result.amount, '')


class ServiceUsesMinimisedTextTests(SimpleTestCase):
    def test_model_never_sees_amount_date_name_or_note(self):
        seen = []

        class SpyModel:
            def parse(self, sentence, categories, today):
                seen.append(sentence)
                return {'type': 'income', 'category': 'Treatments'}

        handle_sentence('Mia Patel paid £60 for Treatments on 2026-11-29, allergic to nickel',
                        ['Mia Patel'], CATEGORIES, TODAY, model=SpyModel())
        for secret in ('Mia', '60', '2026-11-29', 'allergic', 'nickel'):
            self.assertNotIn(secret, seen[0])

    def test_draft_amount_and_date_come_from_the_server_not_the_model(self):
        class ModelThatInventsValues:
            def parse(self, sentence, categories, today):
                return {'type': 'income', 'category': 'Treatments', 'amount': '999', 'date': '2020-01-01'}

        response = handle_sentence('Took £60 for Treatments on 2026-11-29', [], CATEGORIES, TODAY,
                                   model=ModelThatInventsValues())
        self.assertTrue(response.ok)
        self.assertEqual(response.draft['amount'], '60.00')
        self.assertEqual(str(response.draft['date']), '2026-11-29')

    def test_description_is_left_blank_for_the_user_to_type(self):
        response = handle_sentence('Took £60 for Treatments', [], CATEGORIES, TODAY, model=_standin())
        self.assertEqual(response.draft['description'], '')


def _standin():
    from apps.assistant.providers import StandInModel
    return StandInModel()
