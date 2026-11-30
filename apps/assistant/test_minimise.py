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


class TestOnlySwitchTests(SimpleTestCase):
    def test_live_model_is_refused_without_agreement_or_test_only_switch(self):
        from django.core.exceptions import ImproperlyConfigured
        from django.test import override_settings
        from apps.assistant.providers import get_model
        with override_settings(ASSISTANT_PROVIDER='minimax', ASSISTANT_DPA_SIGNED=False,
                               ASSISTANT_TEST_ONLY=False, ASSISTANT_MINIMAX_API_KEY='k'):
            with self.assertRaises(ImproperlyConfigured):
                get_model()

    def test_test_only_switch_allows_the_live_model_for_dummy_data(self):
        from django.test import override_settings
        from apps.assistant.providers import get_model, MiniMaxModel
        with override_settings(ASSISTANT_PROVIDER='minimax', ASSISTANT_DPA_SIGNED=False,
                               ASSISTANT_TEST_ONLY=True, ASSISTANT_MINIMAX_API_KEY='k'):
            self.assertIsInstance(get_model(), MiniMaxModel)


class MiniMaxClientTests(SimpleTestCase):
    def _model(self, reply=None, error=None):
        from apps.assistant.providers import MiniMaxModel
        sent = {}

        def fake_post(url, headers, body, timeout):
            sent.update(url=url, headers=headers, body=body)
            if error:
                raise error
            return reply

        return MiniMaxModel(api_key='test-key', base_url='https://example.test/v1',
                            model_name='MiniMax-M3', post=fake_post), sent

    def test_request_carries_only_the_minimised_sentence_and_category_list(self):
        model, sent = self._model(reply={'content': [{'type': 'text', 'text': '{"type": "income", "category": "Treatments"}'}]})
        model.parse('took [AMOUNT] for treatments from [client 1]', CATEGORIES, TODAY)
        self.assertIn('took [AMOUNT] for treatments from [client 1]', sent['body']['messages'][0]['content'])
        self.assertNotIn('60', str(sent['body']))
        self.assertEqual(sent['url'], 'https://example.test/v1/messages')
        self.assertEqual(sent['headers']['x-api-key'], 'test-key')

    def test_reply_is_read_as_a_draft_dict(self):
        model, _ = self._model(reply={'content': [{'type': 'text', 'text': '{"type": "expense", "category": "Retail Stock"}'}]})
        self.assertEqual(model.parse('bought stock', CATEGORIES, TODAY),
                         {'type': 'expense', 'category': 'Retail Stock'})

    def test_bad_reply_gives_nothing_so_the_user_is_asked(self):
        model, _ = self._model(reply={'content': [{'type': 'text', 'text': 'sorry, not JSON'}]})
        self.assertEqual(model.parse('took cash', CATEGORIES, TODAY), {})

    def test_network_failure_gives_nothing_rather_than_crashing(self):
        model, _ = self._model(error=OSError('timeout'))
        self.assertEqual(model.parse('took cash', CATEGORIES, TODAY), {})

    def test_get_model_needs_a_key(self):
        from django.core.exceptions import ImproperlyConfigured
        from django.test import override_settings
        from apps.assistant.providers import get_model, MiniMaxModel
        with override_settings(ASSISTANT_PROVIDER='minimax', ASSISTANT_DPA_SIGNED=True,
                               ASSISTANT_MINIMAX_API_KEY=''):
            with self.assertRaises(ImproperlyConfigured):
                get_model()
        with override_settings(ASSISTANT_PROVIDER='minimax', ASSISTANT_DPA_SIGNED=True,
                               ASSISTANT_MINIMAX_API_KEY='k'):
            self.assertIsInstance(get_model(), MiniMaxModel)
