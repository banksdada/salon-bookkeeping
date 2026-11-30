from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account


class HelpPageTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account()
        self.client.force_login(self.user)

    def test_help_page_loads_for_logged_in_user(self):
        response = self.client.get(reverse('frontend:help'))
        self.assertEqual(response.status_code, 200)

    def test_help_page_has_user_stories(self):
        response = self.client.get(reverse('frontend:help'))
        self.assertContains(response, 'As a salon owner, I want to')
        self.assertContains(response, 'record an income')
        self.assertContains(response, 'set aside money for tax')

    def test_help_is_linked_from_navigation(self):
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertContains(response, f'href="{reverse("frontend:help")}"')

    def test_help_is_prominent_on_dashboard(self):
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertContains(response, 'Help guide')

    def test_help_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse('frontend:help'))
        self.assertEqual(response.status_code, 302)
