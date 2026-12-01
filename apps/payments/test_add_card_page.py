from unittest.mock import MagicMock, patch

from django.test import TestCase
from django.urls import reverse

from apps.payments.test_access import make_account


class AddCardPageTests(TestCase):
    @patch('apps.payments.views.stripe.SetupIntent.create', return_value=MagicMock(client_secret='seti_secret_1'))
    def test_add_card_page_loads_stripe_and_draws_the_card_box(self, _si):
        _, user = make_account(status='trialing')
        self.client.force_login(user)
        response = self.client.get(reverse('payments:method-create'))
        self.assertContains(response, 'https://js.stripe.com/v3/')
        self.assertContains(response, "Stripe('")
        self.assertContains(response, "confirmCardSetup")
        self.assertContains(response, 'seti_secret_1')

    @patch('apps.payments.views.stripe.SetupIntent.create', return_value=MagicMock(client_secret='seti_secret_2'))
    def test_add_card_page_explains_when_the_card_box_cannot_load(self, _si):
        _, user = make_account(status='trialing')
        self.client.force_login(user)
        response = self.client.get(reverse('payments:method-create'))
        self.assertContains(response, 'The card box could not load')
