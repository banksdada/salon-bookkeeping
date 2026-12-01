from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.frontend.signup_protection import make_token


def payload(email, invite_code=''):
    return {
        'salon_name': 'Open Salon', 'email': email,
        'password': 'secure123', 'password_confirm': 'secure123',
        'invite_code': invite_code, 'form_token': make_token(), 'accept_terms': 'on',
    }


@override_settings(SIGNUP_MIN_SECONDS=0)
@patch('apps.payments.utils.create_stripe_customer', return_value='cus_open')
@patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_test')))
class OpenSignupTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'], SIGNUP_INVITE_REQUIRED=False)
    def test_signup_without_invite_code_creates_account(self, _m):
        response = self.client.post('/auth/signup/', payload('open1@example.com'))
        self.assertRedirects(response, '/auth/signup/check-email/')
        self.assertTrue(User.objects.filter(username='open1@example.com').exists())

    @override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'], SIGNUP_INVITE_REQUIRED=True)
    def test_invite_required_setting_still_blocks_missing_code(self, _m):
        self.client.post('/auth/signup/', payload('open2@example.com'))
        self.assertFalse(User.objects.filter(username='open2@example.com').exists())

    @override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'], SIGNUP_INVITE_REQUIRED=True)
    def test_invite_required_setting_accepts_valid_code(self, _m):
        self.client.post('/auth/signup/', payload('open3@example.com', 'BBU-TEST-1'))
        self.assertTrue(User.objects.filter(username='open3@example.com').exists())

    def test_invite_is_not_required_by_default(self, _m):
        self.client.post('/auth/signup/', payload('open4@example.com'))
        self.assertTrue(User.objects.filter(username='open4@example.com').exists())
