from decimal import Decimal
from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from apps.core.models import Profile
from apps.payments.models import PricingTier, TenantSubscription
from apps.salon.models import HMRCCategory, Transaction
from apps.tenants.models import Tenant


def make_owner(email='owner@example.com', sub_id='sub_123'):
    tenant = Tenant.objects.create(name='Close Me', slug='close-me')
    user = User.objects.create_user(username=email, email=email, password='longpassword1')
    Profile.objects.create(user=user, tenant=tenant)
    tier, _ = PricingTier.objects.get_or_create(
        name='Starter',
        defaults={'price_per_month': Decimal('15.00'), 'stripe_product_id': 'prod_x',
                  'stripe_price_id': 'price_x'},
    )
    TenantSubscription.objects.create(
        tenant=tenant, pricing_tier=tier, stripe_customer_id=f'cus_{tenant.id}',
        stripe_subscription_id=sub_id, status='active',
    )
    return tenant, user


class AccountCloseTests(TestCase):
    def setUp(self):
        self.tenant, self.user = make_owner()
        self.client.force_login(self.user)
        self.url = reverse('frontend:account_delete')

    def test_delete_page_offers_export_and_typed_confirmation(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Download my records')
        self.assertContains(response, 'Type DELETE to confirm')

    def test_wrong_confirmation_does_nothing(self):
        with patch('apps.frontend.account_closure.stripe.Subscription.cancel') as cancel:
            self.client.post(self.url, {'confirm': 'delete please'})
        cancel.assert_not_called()
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_typed_delete_cancels_billing_and_closes_login(self):
        with patch('apps.frontend.account_closure.stripe.Subscription.cancel') as cancel:
            response = self.client.post(self.url, {'confirm': 'DELETE'})
        cancel.assert_called_once_with('sub_123')
        self.assertRedirects(response, reverse('frontend:account_closed'))
        self.user.refresh_from_db()
        self.tenant.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertFalse(self.tenant.is_active)
        self.assertNotIn('owner@example.com', self.user.email)
        self.assertFalse(self.user.has_usable_password())
        sub = TenantSubscription.objects.get(tenant=self.tenant)
        self.assertEqual(sub.status, 'canceled')

    def test_financial_records_are_kept_for_retention(self):
        category = HMRCCategory.objects.create(tenant=self.tenant, name='Retail Stock')
        Transaction.objects.create(
            tenant=self.tenant, beautician=self.user, amount=Decimal('10.00'),
            date=date(2026, 11, 1), category=category,
        )
        with patch('apps.frontend.account_closure.stripe.Subscription.cancel'):
            self.client.post(self.url, {'confirm': 'DELETE'})
        self.assertEqual(Transaction.objects.filter(tenant=self.tenant).count(), 1)

    def test_closed_owner_cannot_log_back_in(self):
        with patch('apps.frontend.account_closure.stripe.Subscription.cancel'):
            self.client.post(self.url, {'confirm': 'DELETE'})
        self.client.logout()
        self.assertFalse(self.client.login(username='owner@example.com', password='longpassword1'))

    def test_stripe_failure_still_closes_but_is_reported(self):
        import stripe
        with patch('apps.frontend.account_closure.stripe.Subscription.cancel',
                   side_effect=stripe.error.StripeError('down')):
            response = self.client.post(self.url, {'confirm': 'DELETE'}, follow=True)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertContains(response, 'billing could not be cancelled')
