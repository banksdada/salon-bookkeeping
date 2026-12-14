"""Daily AI cap tests (global_test.md #1)."""
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.payments.test_access import make_account
from apps.salon.models import Client, HMRCCategory


class AssistantDailyCapTests(TestCase):
    def setUp(self):
        cache.clear()
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)
        HMRCCategory.objects.create(tenant=self.tenant, name="Treatments")
        Client.objects.create(tenant=self.tenant, name="Mia Patel")

    @override_settings(ASSISTANT_DAILY_CAP_PER_USER=1)
    def test_requests_over_the_daily_cap_are_refused_without_a_draft(self):
        url = reverse("frontend:assistant")
        payload = {"sentence": "Took £60 for Treatments from Mia Patel"}

        first = self.client.post(url, payload)
        self.assertContains(first, 'value="60.00"')

        second = self.client.post(url, payload)
        self.assertContains(second, "AI assistant limit")
        self.assertNotContains(second, 'value="60.00"')
