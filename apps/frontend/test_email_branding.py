import re
from unittest.mock import MagicMock, patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.frontend.signup_protection import make_token


@override_settings(SIGNUP_MIN_SECONDS=0, SIGNUP_INVITE_REQUIRED=False)
@patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_test')))
@patch('apps.payments.utils.create_stripe_customer', return_value='cus_brand')
class ConfirmationEmailBrandingTests(TestCase):
    def setUp(self):
        cache.clear()
        with patch('apps.payments.utils.create_stripe_customer', return_value='cus_brand'), \
                patch('apps.payments.utils.create_subscription_with_trial',
                      new=MagicMock(return_value=MagicMock(id='sub_test'))):
            self.client.post('/auth/signup/', {
                'salon_name': 'Brand Salon', 'email': 'brand@example.com',
                'password': 'secure123', 'password_confirm': 'secure123',
                'form_token': make_token(),
                'accept_terms': 'on',
            })
        self.message = mail.outbox[0]

    def html(self):
        parts = [body for body, mime in self.message.alternatives if mime == 'text/html']
        self.assertEqual(len(parts), 1, 'expected one HTML version')
        return parts[0]

    def test_email_has_an_html_version(self, _m):
        self.html()

    def test_html_uses_brand_accent_colour(self, _m):
        self.assertIn('#C4325B', self.html())

    def test_html_shows_the_logo_from_the_live_domain(self, _m):
        self.assertIn('http://testserver/static/img/logo.jpg', self.html())

    def test_html_and_text_both_contain_the_confirmation_link(self, _m):
        link = re.search(r'https?://\S+/auth/confirm/\S+/', self.message.body).group(0)
        self.assertIn(link, self.html())
        self.assertIn(link, self.message.body)
