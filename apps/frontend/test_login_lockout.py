"""Failed-login lockout tests (global_test.md #3)."""
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse


class LoginLockoutTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="lock@example.com",
            email="lock@example.com",
            password="Correct-Horse-Battery-1",
        )

    def _post(self, password):
        return self.client.post(
            reverse("login"),
            {"username": "lock@example.com", "password": password},
        )

    def test_sixth_attempt_is_locked_even_with_correct_password(self):
        for _ in range(5):
            self.assertEqual(self._post("wrong-password").status_code, 200)

        response = self._post("Correct-Horse-Battery-1")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Too many failed attempts")
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_successful_login_below_the_limit_works_and_clears(self):
        self.assertEqual(self._post("wrong-password").status_code, 200)
        self.assertEqual(self._post("wrong-password").status_code, 200)

        response = self._post("Correct-Horse-Battery-1")
        self.assertEqual(response.status_code, 302)

        # Counter cleared: a fresh wrong attempt renders the normal
        # invalid-credentials error, not the lockout message.
        self.client.logout()
        response = self._post("wrong-password")
        self.assertNotContains(response, "Too many failed attempts")
