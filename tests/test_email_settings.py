import importlib
import os
from unittest import mock

from django.test import SimpleTestCase

EMAIL_ENV = [
    'EMAIL_HOST', 'EMAIL_PORT', 'EMAIL_HOST_USER', 'EMAIL_HOST_PASSWORD',
    'EMAIL_USE_TLS', 'EMAIL_USE_SSL', 'DEFAULT_FROM_EMAIL',
]


def load_settings(**env):
    """Re-evaluate config.settings with only the given email env vars set."""
    clean = {k: v for k, v in os.environ.items() if k not in EMAIL_ENV}
    clean.update(env)
    with mock.patch.dict(os.environ, clean, clear=True):
        import config.settings as settings_module
        return importlib.reload(settings_module)


class EmailSettingsTests(SimpleTestCase):
    def tearDown(self):
        load_settings()

    def test_console_backend_without_email_host(self):
        s = load_settings()
        self.assertEqual(s.EMAIL_BACKEND, 'django.core.mail.backends.console.EmailBackend')

    def test_default_from_email(self):
        s = load_settings()
        self.assertEqual(s.DEFAULT_FROM_EMAIL, 'Beauty Booked Up <noreply@beautybookedup.co.uk>')

    def test_default_from_email_from_env(self):
        s = load_settings(DEFAULT_FROM_EMAIL='Hi <hi@example.com>')
        self.assertEqual(s.DEFAULT_FROM_EMAIL, 'Hi <hi@example.com>')

    def test_smtp_when_email_host_set(self):
        s = load_settings(
            EMAIL_HOST='smtp.example.com', EMAIL_HOST_USER='u', EMAIL_HOST_PASSWORD='p',
        )
        self.assertEqual(s.EMAIL_BACKEND, 'django.core.mail.backends.smtp.EmailBackend')
        self.assertEqual(s.EMAIL_HOST, 'smtp.example.com')
        self.assertEqual(s.EMAIL_PORT, 587)
        self.assertEqual(s.EMAIL_HOST_USER, 'u')
        self.assertEqual(s.EMAIL_HOST_PASSWORD, 'p')
        self.assertTrue(s.EMAIL_USE_TLS)

    def test_implicit_ssl_for_port_465(self):
        s = load_settings(EMAIL_HOST='mail.example.com', EMAIL_PORT='465', EMAIL_USE_SSL='True', EMAIL_USE_TLS='False')
        self.assertEqual(s.EMAIL_PORT, 465)
        self.assertTrue(s.EMAIL_USE_SSL)
        self.assertFalse(s.EMAIL_USE_TLS)

    def test_ssl_turns_off_starttls_even_by_default(self):
        s = load_settings(EMAIL_HOST='mail.example.com', EMAIL_PORT='465', EMAIL_USE_SSL='True')
        self.assertTrue(s.EMAIL_USE_SSL)
        self.assertFalse(s.EMAIL_USE_TLS)

    def test_smtp_overrides(self):
        s = load_settings(EMAIL_HOST='smtp.example.com', EMAIL_PORT='25', EMAIL_USE_TLS='False')
        self.assertEqual(s.EMAIL_PORT, 25)
        self.assertFalse(s.EMAIL_USE_TLS)
