from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account


class HelpGuideCoversNewFeaturesTests(TestCase):
    def setUp(self):
        _, self.user = make_account()
        self.client.force_login(self.user)

    def test_help_guide_explains_each_new_feature(self):
        response = self.client.get(reverse('frontend:help'))
        for heading in ['Supplier bills', 'Client invoices', 'Email to client', 'My business details',
                        'Receipts', 'Staff and paydays', "Owner's drawings", 'Download my data']:
            self.assertContains(response, heading)

    def test_help_guide_explains_calendar_features(self):
        response = self.client.get(reverse('frontend:help'))
        for heading in ['Calendar and appointments', 'Team calendars', 'Calendar page']:
            self.assertContains(response, heading)

    def test_help_guide_mentions_the_trial_countdown(self):
        response = self.client.get(reverse('frontend:help'))
        self.assertContains(response, 'shows how many days are left')

    def test_help_guide_explains_failed_payments(self):
        response = self.client.get(reverse('frontend:help'))
        self.assertContains(response, 'what happens if a card payment fails')
