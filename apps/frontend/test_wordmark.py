from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account


class SiteWordmarkTests(TestCase):
    def setUp(self):
        _, self.user = make_account()
        self.client.force_login(self.user)

    def test_wordmark_has_three_differently_coloured_parts(self):
        response = self.client.get(reverse('frontend:help'))
        self.assertContains(response, '<tspan class="wm-beauty">BEAUTY</tspan>')
        self.assertContains(response, '<tspan class="wm-booked">BOOKED</tspan>')
        self.assertContains(response, '<tspan class="wm-up">UP</tspan>')
