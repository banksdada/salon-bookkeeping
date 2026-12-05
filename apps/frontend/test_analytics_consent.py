from django.test import TestCase, override_settings
from django.urls import reverse


class AnalyticsConsentTests(TestCase):
    @override_settings(GTM_CONTAINER_ID='')
    def test_nothing_is_added_when_no_container_id_is_set(self):
        response = self.client.get(reverse('login'))
        self.assertNotContains(response, 'consent-banner')
        self.assertNotContains(response, 'googletagmanager')

    @override_settings(GTM_CONTAINER_ID='GTM-TEST123')
    def test_banner_and_loader_appear_when_container_id_is_set(self):
        response = self.client.get(reverse('login'))
        self.assertContains(response, 'id="consent-banner"')
        self.assertContains(response, 'data-gtm-id="GTM-TEST123"')
        self.assertContains(response, 'id="consent-accept"')
        self.assertContains(response, 'id="consent-decline"')
        self.assertContains(response, 'Cookie choice')

    @override_settings(GTM_CONTAINER_ID='GTM-TEST123')
    def test_tag_manager_is_not_in_the_page_html(self):
        # It must only be loaded by the script after Accept, never in the page itself.
        response = self.client.get(reverse('login'))
        self.assertNotContains(response, 'googletagmanager.com')

    def test_privacy_policy_mentions_analytics_cookies(self):
        response = self.client.get(reverse('frontend:privacy'))
        self.assertContains(response, 'Analytics (only if you accept)')
