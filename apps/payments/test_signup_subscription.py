import stripe
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.frontend.signup_protection import make_token
from apps.payments.models import PricingTier, TenantSubscription
from apps.payments.test_access import make_account
from apps.payments.utils import create_subscription_on_signup
from apps.tenants.models import Tenant
from apps.tenants.models import Tenant

class SignupStartsAStripeSubscriptionTests(TestCase):
    def setUp(self):
        self.tenant, _ = make_account()
        self.tier = PricingTier.objects.create(
            name='Full Chair', price_per_month=Decimal('31.50'),
            stripe_product_id='prod_real', stripe_price_id='price_real_3150')

    @patch('apps.payments.utils.create_subscription_with_trial', return_value=MagicMock(id='sub_123'))
    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_new')
    def test_signup_subscribes_the_customer_to_the_tier_price_with_a_7_day_trial(self, _cust, create_trial):
        sub = create_subscription_on_signup(self.tenant, 'owner@example.com', 'Starter', trial_days=7)
        create_trial.assert_called_once_with('cus_new', 'price_real_3150', trial_days=7)
        self.assertEqual(sub.stripe_subscription_id, 'sub_123')
        self.assertEqual(sub.status, 'trialing')
        self.assertIsNotNone(sub.trial_ends_at)

    @override_settings(SIGNUP_MIN_SECONDS=0)
    @patch('apps.payments.utils.create_subscription_with_trial', return_value=MagicMock(id='sub_1'))
    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_signup')
    def test_new_signup_creates_the_full_chair_tier_at_31_50_pounds(self, _cust, _trial):
        cache.clear()
        PricingTier.objects.filter(name='Full Chair').delete()
        self.client.post('/auth/signup/', {
            'salon_name': 'Price Salon', 'email': 'price@example.com',
            'password': 'secure123', 'password_confirm': 'secure123',
            'invite_code': '', 'form_token': make_token(), 'accept_terms': 'on',
        })
        self.assertTrue(User.objects.filter(username='price@example.com').exists())
        tier = PricingTier.objects.get(name='Full Chair')
        self.assertEqual(tier.price_per_month, Decimal('31.50'))
        self.assertTrue(TenantSubscription.objects.filter(stripe_subscription_id='sub_1').exists())

class SignupFailsClosedWhenStripeIsDownTests(TestCase):
    def setUp(self):
        cache.clear()
        PricingTier.objects.create(name='Full Chair', price_per_month=Decimal('31.50'),
                                   stripe_product_id='prod_real', stripe_price_id='price_real_3150')

    @override_settings(SIGNUP_MIN_SECONDS=0)
    @patch('apps.payments.utils.create_subscription_with_trial',
           side_effect=stripe.error.APIConnectionError('Stripe is unreachable'))
    @patch('apps.payments.utils.create_stripe_customer', return_value='cus_down')
    def test_no_account_is_created_when_stripe_cannot_set_up_billing(self, _cust, _trial):
        response = self.client.post('/auth/signup/', {
            'salon_name': 'Offline Salon', 'email': 'offline@example.com',
            'password': 'secure123', 'password_confirm': 'secure123',
            'invite_code': '', 'form_token': make_token(), 'accept_terms': 'on',
        })
        self.assertFalse(User.objects.filter(username='offline@example.com').exists())
        self.assertFalse(Tenant.objects.filter(name='Offline Salon').exists())
        self.assertFalse(TenantSubscription.objects.filter(stripe_customer_id__startswith='cus_local_').exists())
        self.assertContains(response, 'set up your subscription just now')
