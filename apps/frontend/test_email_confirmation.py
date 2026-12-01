import re
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.frontend.signup_protection import make_token


@override_settings(SIGNUP_INVITE_CODES=['BBU-TEST-1'], SIGNUP_MIN_SECONDS=0)
@patch('apps.payments.utils.create_stripe_customer', return_value='cus_email_test')
@patch('apps.payments.utils.create_subscription_with_trial', new=MagicMock(return_value=MagicMock(id='sub_test')))
class EmailConfirmationTests(TestCase):
    email = 'confirm@example.com'

    def setUp(self):
        cache.clear()  # sign-up attempts are rate limited per IP

    def signup(self, **overrides):
        data = {
            'salon_name': 'Confirm Salon',
            'email': self.email,
            'password': 'secure123',
            'password_confirm': 'secure123',
            'invite_code': 'BBU-TEST-1',
            'form_token': make_token(),
            'accept_terms': 'on',
        }
        data.update(overrides)
        return self.client.post('/auth/signup/', data)

    def link(self):
        match = re.search(r'https?://\S+/auth/confirm/\S+/', mail.outbox[0].body)
        self.assertIsNotNone(match, mail.outbox[0].body)
        return match.group(0)

    def test_signup_creates_inactive_user_and_sends_one_email(self, _m):
        response = self.signup()
        self.assertRedirects(response, '/auth/signup/check-email/')
        user = User.objects.get(username=self.email)
        self.assertFalse(user.is_active)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.email])
        self.assertTrue(self.link().startswith('http://testserver/auth/confirm/'))

    def test_signup_does_not_log_user_in(self, _m):
        self.signup()
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_check_email_page_renders(self, _m):
        response = self.client.get('/auth/signup/check-email/')
        self.assertContains(response, 'Check your email')

    def test_link_activates_user(self, _m):
        self.signup()
        response = self.client.get(self.link())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.get(username=self.email).is_active)

    def test_activated_user_can_log_in(self, _m):
        self.signup()
        self.client.get(self.link())
        self.assertTrue(self.client.login(username=self.email, password='secure123'))

    def test_inactive_user_cannot_log_in(self, _m):
        self.signup()
        self.assertFalse(self.client.login(username=self.email, password='secure123'))
        response = self.client.post('/accounts/login/', {
            'username': self.email, 'password': 'secure123',
        })
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_tampered_token_does_not_activate(self, _m):
        self.signup()
        link = self.link()
        tampered = link[:-2] + ('a' if link[-2] != 'a' else 'b') + '/'
        response = self.client.get(tampered)
        self.assertContains(response, 'invalid or has expired', status_code=400)
        self.assertFalse(User.objects.get(username=self.email).is_active)

    def test_garbage_uid_does_not_error(self, _m):
        response = self.client.get('/auth/confirm/zzzz/abc-123/')
        self.assertContains(response, 'invalid or has expired', status_code=400)

    def test_reused_token_cannot_reactivate_a_deactivated_user(self, _m):
        self.signup()
        link = self.link()
        self.client.get(link)
        User.objects.filter(username=self.email).update(is_active=False)
        response = self.client.get(link)
        self.assertContains(response, 'invalid or has expired', status_code=400)
        self.assertFalse(User.objects.get(username=self.email).is_active)

    def test_password_reset_token_is_not_accepted(self, _m):
        from django.contrib.auth.tokens import default_token_generator
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode
        self.signup()
        user = User.objects.get(username=self.email)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        response = self.client.get(f'/auth/confirm/{uid}/{default_token_generator.make_token(user)}/')
        self.assertContains(response, 'invalid or has expired', status_code=400)
        self.assertFalse(User.objects.get(username=self.email).is_active)

    @override_settings(SIGNUP_INVITE_REQUIRED=True)
    def test_invite_code_still_required(self, _m):
        response = self.signup(invite_code='NOPE')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(User.objects.filter(username=self.email).exists())
