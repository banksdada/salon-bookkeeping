from unittest.mock import patch

import stripe
from django.test import TestCase
from django.urls import reverse

from apps.payments.models import PaymentMethod, TenantSubscription
from apps.payments.test_access import make_account

ERROR_TEXT = 'We could not save that card. Please try again.'


class CardVerificationTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_account(status='trialing')
        self.customer_id = TenantSubscription.objects.get(
            tenant=self.tenant).stripe_customer_id
        self.client.force_login(self.user)
        self.url = reverse('payments:method-create')

    def post_card(self):
        return self.client.post(self.url, {
            'stripe_payment_method_id': 'pm_browser',
            'card_last_four': '0000',
            'card_brand': 'fakebrand',
            'is_default': 'on',
        })

    @staticmethod
    def stripe_pm(customer, last4='4242', brand='visa'):
        return {'id': 'pm_browser', 'customer': customer,
                'card': {'last4': last4, 'brand': brand}}

    def test_matching_customer_saved_with_stripe_values(self):
        with patch('stripe.PaymentMethod.retrieve',
                   return_value=self.stripe_pm(self.customer_id)) as retrieve:
            response = self.post_card()
        retrieve.assert_called_once_with('pm_browser')
        self.assertEqual(response.status_code, 302)
        pm = PaymentMethod.objects.get()
        self.assertEqual(pm.tenant, self.tenant)
        self.assertEqual(pm.card_last_four, '4242')
        self.assertEqual(pm.card_brand, 'visa')
        self.assertEqual(pm.stripe_payment_method_id, 'pm_browser')

    def test_other_customers_card_rejected(self):
        with patch('stripe.PaymentMethod.retrieve',
                   return_value=self.stripe_pm('cus_someone_else')):
            response = self.post_card()
        self.assertContains(response, ERROR_TEXT)
        self.assertEqual(PaymentMethod.objects.count(), 0)

    def test_unattached_card_rejected(self):
        with patch('stripe.PaymentMethod.retrieve',
                   return_value=self.stripe_pm(None)):
            response = self.post_card()
        self.assertContains(response, ERROR_TEXT)
        self.assertEqual(PaymentMethod.objects.count(), 0)

    def test_stripe_error_rejected_and_logged(self):
        error = stripe.error.APIConnectionError('network down')
        with patch('stripe.PaymentMethod.retrieve', side_effect=error), \
                self.assertLogs('apps.payments.views', level='ERROR'):
            response = self.post_card()
        self.assertContains(response, ERROR_TEXT)
        self.assertEqual(PaymentMethod.objects.count(), 0)
