from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.test import TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


class PasswordResetBrandingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('reset@example.com', 'reset@example.com', 'old-pass-123')

    def test_new_password_page_uses_brand_layout(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        url = reverse('password_reset_confirm', kwargs={'uidb64': uid, 'token': token})
        response = self.client.get(url, follow=True)
        self.assertContains(response, 'Enter a new password')
        self.assertContains(response, 'auth-split')
        self.assertNotContains(response, 'breadcrumbs')

    def test_reset_complete_page_uses_brand_layout(self):
        response = self.client.get(reverse('password_reset_complete'))
        self.assertContains(response, 'auth-split')
        self.assertNotContains(response, 'breadcrumbs')

    def test_reset_done_page_uses_brand_layout(self):
        response = self.client.get(reverse('password_reset_done'))
        self.assertContains(response, 'auth-split')
        self.assertNotContains(response, 'breadcrumbs')
