from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from django.test import TestCase

from apps.payments.access import trial_days_left
from apps.payments.test_access import make_account


class TrialBannerTests(TestCase):
    def test_trialing_account_sees_days_left_and_the_end_date(self):
        ends = timezone.now() + timedelta(days=5) - timedelta(minutes=1)
        _, user = make_account(status='trialing', trial_ends_at=ends)
        self.client.force_login(user)
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertContains(response, 'Free trial: 5 days left')
        self.assertContains(response, ends.strftime('%d %b %Y'))

    def test_active_subscriber_sees_no_trial_countdown(self):
        _, user = make_account(status='active')
        self.client.force_login(user)
        response = self.client.get(reverse('frontend:dashboard'))
        self.assertNotContains(response, 'days left')

    def test_days_left_is_none_without_a_trial(self):
        tenant, _ = make_account(status='active')
        self.assertIsNone(trial_days_left(tenant))


class TrialBannerColourTests(TestCase):
    def banner_for(self, days):
        ends = timezone.now() + timedelta(days=days) - timedelta(minutes=1)
        _, user = make_account(status='trialing', trial_ends_at=ends)
        self.client.force_login(user)
        return self.client.get(reverse('frontend:dashboard'))

    def test_more_than_three_days_left_is_blue(self):
        self.assertContains(self.banner_for(5), 'alert alert-info')

    def test_last_three_days_are_amber(self):
        self.assertContains(self.banner_for(2), 'alert alert-warning')

    def test_last_day_is_red(self):
        self.assertContains(self.banner_for(1), 'alert alert-danger')
