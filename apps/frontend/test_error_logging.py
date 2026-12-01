from django.conf import settings
from django.test import SimpleTestCase


class ErrorLoggingTests(SimpleTestCase):
    def test_server_errors_are_printed_to_the_console_log(self):
        request_logger = settings.LOGGING['loggers']['django.request']
        self.assertIn('console', request_logger['handlers'])
        self.assertEqual(request_logger['level'], 'ERROR')
