import re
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


@override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'], SIGNUP_MIN_SECONDS=0)
class HoneypotTests(TestCase):
    def setUp(self):
        cache.clear()

    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_x')
    def test_filled_honeypot_creates_no_user(self, _m):
        token = rendered_token(self.client)  # otherwise valid, so only the honeypot can reject
        response = self.client.post(SIGNUP_URL, payload(website='http://spam.example', form_token=token))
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


def rendered_token(client):
    html = client.get(SIGNUP_URL).content.decode()
    return re.search(r'name="form_token" value="([^"]+)"', html).group(1)


@override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'])
class TimingTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_submitted_too_fast_creates_no_user(self):
        token = rendered_token(self.client)  # default minimum is 3 seconds
        response = self.client.post(SIGNUP_URL, payload(form_token=token))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='bot-test@example.com').exists())

    @override_settings(SIGNUP_MIN_SECONDS=0)
    def test_tampered_token_creates_no_user(self):
        token = rendered_token(self.client)
        response = self.client.post(SIGNUP_URL, payload(form_token=token[:-3] + 'abc'))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='bot-test@example.com').exists())

    @override_settings(SIGNUP_MIN_SECONDS=0)
    def test_missing_token_creates_no_user(self):
        self.client.post(SIGNUP_URL, payload())
        self.assertFalse(User.objects.filter(username='bot-test@example.com').exists())

    @override_settings(SIGNUP_MIN_SECONDS=0)
    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_x')
    def test_valid_token_with_zero_minimum_creates_user(self, _m):
        token = rendered_token(self.client)
        response = self.client.post(SIGNUP_URL, payload(form_token=token))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username='bot-test@example.com').exists())
