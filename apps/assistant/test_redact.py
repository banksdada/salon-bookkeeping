from django.test import SimpleTestCase

from apps.assistant.redact import Redaction


class RedactTests(SimpleTestCase):
    def test_client_names_are_replaced_before_sending(self):
        r = Redaction(['Mia Patel', 'Jo'])
        text = r.redact("Took £60 cash from Mia Patel for a cut, Jo paid by card")
        self.assertNotIn('Mia Patel', text)
        self.assertNotIn('Jo paid', text)
        self.assertIn('[client 1]', text)
        self.assertIn('[client 2]', text)

    def test_restore_puts_names_back_for_the_screen(self):
        r = Redaction(['Mia Patel'])
        r.redact('Took £60 from Mia Patel')
        self.assertEqual(r.restore('Draft: £60 from [client 1]'), 'Draft: £60 from Mia Patel')

    def test_names_not_on_the_client_list_are_left_alone(self):
        r = Redaction(['Mia Patel'])
        self.assertEqual(r.redact('Paid by Sam'), 'Paid by Sam')

    def test_longer_names_are_matched_first(self):
        r = Redaction(['Mia', 'Mia Patel'])
        self.assertEqual(r.redact('Mia Patel paid'), '[client 1] paid')

    def test_case_insensitive_match(self):
        r = Redaction(['Mia Patel'])
        self.assertEqual(r.redact('from mia patel'), 'from [client 1]')
