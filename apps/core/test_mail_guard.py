"""Tests for the outbound-mail guards (global_test.md #1)."""
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from apps.core.mail_guard import DailyMailCap, domain_deliverable


class DailyMailCapTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @override_settings(MAIL_DAILY_CAP=2)
    def test_allows_up_to_the_cap_then_blocks(self):
        self.assertTrue(DailyMailCap.allow())
        self.assertTrue(DailyMailCap.allow())
        self.assertFalse(DailyMailCap.allow())

    @override_settings(MAIL_DAILY_CAP=0)
    def test_zero_cap_disables_the_guard(self):
        for _ in range(5):
            self.assertTrue(DailyMailCap.allow())


class DomainDeliverableTests(SimpleTestCase):
    def test_domain_with_mx_is_deliverable(self):
        self.assertTrue(domain_deliverable("user@gmail.com", enforce=True))

    def test_nonexistent_domain_is_not_deliverable(self):
        self.assertFalse(
            domain_deliverable("user@nonexistent-domain-xyz.invalid", enforce=True)
        )
