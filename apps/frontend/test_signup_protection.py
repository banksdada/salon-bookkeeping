from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings

SIGNUP_URL = '/auth/signup/'


def payload(email='bot-test@example.com', **extra):
    data = {
        'salon_name': 'Protected Salon',
        'email': email,
        'password': 'secure123',
        'password_confirm': 'secure123',
        'invite_code': 'BBU-TEST-1',
    }
    data.update(extra)
    return data


@override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'])
class HoneypotTests(TestCase):
    def setUp(self):
        cache.clear()

    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_x')
    def test_filled_honeypot_creates_no_user(self, _m):
        response = self.client.post(SIGNUP_URL, payload(website='http://spam.example'))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='bot-test@example.com').exists())
        self.assertNotContains(response, 'honeypot')

    def test_honeypot_field_is_rendered_hidden_with_css_and_attributes(self):
        html = self.client.get(SIGNUP_URL).content.decode()
        self.assertIn('name="website"', html)
        self.assertIn('tabindex="-1"', html)
        self.assertIn('autocomplete="off"', html)
        self.assertIn('aria-hidden="true"', html)
        self.assertNotIn('type="hidden" name="website"', html)
