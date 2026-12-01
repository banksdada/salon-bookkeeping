import re
from unittest.mock import MagicMock, patch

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
        'accept_terms': 'on',
    }
    data.update(extra)
    return data


@override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'], SIGNUP_MIN_SECONDS=0)
class HoneypotTests(TestCase):
    def setUp(self):
        cache.clear()

    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_x')
    @patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_test')))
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
    @patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_test')))
    def test_valid_token_with_zero_minimum_creates_user(self, _m):
        token = rendered_token(self.client)
        response = self.client.post(SIGNUP_URL, payload(form_token=token))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username='bot-test@example.com').exists())


@override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'], SIGNUP_INVITE_REQUIRED=True, SIGNUP_MIN_SECONDS=0)
class RateLimitTests(TestCase):
    def setUp(self):
        cache.clear()

    def attempt(self, email, ip='10.0.0.1', **extra):
        return self.client.post(
            SIGNUP_URL, payload(email, form_token=rendered_token(self.client), **extra),
            REMOTE_ADDR=ip,
        )

    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_x')
    @patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_test')))
    def test_sixth_attempt_from_one_ip_is_rejected(self, _m):
        for i in range(5):  # invalid invite code: still counts as an attempt
            self.attempt(f'ip{i}@example.com', invite_code='NOPE')
        response = self.attempt('ip-valid@example.com')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Too many attempts')
        self.assertFalse(User.objects.filter(username='ip-valid@example.com').exists())

    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_x')
    @patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_test')))
    def test_fifth_attempt_from_one_ip_is_still_allowed(self, _m):
        for i in range(4):
            self.attempt(f'ok{i}@example.com', invite_code='NOPE')
        self.assertEqual(self.attempt('ok-valid@example.com').status_code, 302)

    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_x')
    @patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_test')))
    def test_fourth_attempt_for_one_email_is_rejected(self, _m):
        for i in range(3):  # different IPs, so only the email limit can trip
            self.attempt('same@example.com', ip=f'10.0.1.{i}', invite_code='NOPE')
        response = self.attempt('same@example.com', ip='10.0.1.99')
        self.assertContains(response, 'Too many attempts')
        self.assertFalse(User.objects.filter(username='same@example.com').exists())

    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_x')
    @patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_test')))
    def test_x_forwarded_for_is_ignored(self, _m):
        for i in range(5):
            self.client.post(SIGNUP_URL, payload(f'xff{i}@example.com', invite_code='NOPE'),
                             REMOTE_ADDR='10.0.2.1', HTTP_X_FORWARDED_FOR=f'1.1.1.{i}')
        response = self.client.post(
            SIGNUP_URL, payload('xff-valid@example.com', form_token=rendered_token(self.client)),
            REMOTE_ADDR='10.0.2.1', HTTP_X_FORWARDED_FOR='9.9.9.9')
        self.assertContains(response, 'Too many attempts')
