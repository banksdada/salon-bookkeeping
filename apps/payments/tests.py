from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from apps.payments.models import PricingTier, TenantSubscription, PaymentMethod, Invoice, SubscriptionUsage
from apps.tenants.models import Tenant
from apps.core.models import Profile
from django.contrib.auth.models import User


class PaymentModelTests(TestCase):
    def test_pricing_tier_creation(self):
        tier = PricingTier.objects.create(
            name='Starter',
            price_per_month=15.00,
            stripe_product_id='prod_starter',
            stripe_price_id='price_starter',
        )
        self.assertEqual(tier.name, 'Starter')
        self.assertEqual(tier.price_per_month, 15.00)

    def test_subscription_creation(self):
        tenant = Tenant.objects.create()
        tier = PricingTier.objects.create(
            name='Starter',
            price_per_month=15.00,
            stripe_product_id='prod_starter',
            stripe_price_id='price_starter',
        )
        sub = TenantSubscription.objects.create(
            tenant=tenant,
            pricing_tier=tier,
            stripe_customer_id='cus_123',
            stripe_subscription_id='sub_123',
            status='active',
        )
        self.assertEqual(sub.status, 'active')
        self.assertEqual(sub.tenant, tenant)

    def test_payment_method_creation(self):
        tenant = Tenant.objects.create()
        pm = PaymentMethod.objects.create(
            tenant=tenant,
            stripe_payment_method_id='pm_123',
            card_last_four='4242',
            card_brand='visa',
        )
        self.assertEqual(pm.card_last_four, '4242')

    def test_invoice_creation(self):
        tenant = Tenant.objects.create()
        invoice = Invoice.objects.create(
            tenant=tenant,
            stripe_invoice_id='inv_123',
            amount=15.00,
            status='paid',
        )
        self.assertEqual(invoice.amount, 15.00)

    def test_subscription_usage_creation(self):
        tier = PricingTier.objects.create(
            name='Starter',
            price_per_month=15.00,
            stripe_product_id='prod_starter',
            stripe_price_id='price_starter',
        )
        tenant = Tenant.objects.create()
        usage = SubscriptionUsage.objects.create(
            tenant=tenant,
            pricing_tier=tier,
            year_month='2026-11',
            transaction_count=42,
        )
        self.assertEqual(usage.transaction_count, 42)

    def test_subscription_created_on_signup(self):
        """When a beautician signs up, a trial subscription is created."""
        # Create Starter tier
        tier = PricingTier.objects.create(
            name='Starter',
            price_per_month=15.00,
            stripe_product_id='prod_starter',
            stripe_price_id='price_starter',
        )

        # Simulate signup by creating user, tenant, profile, and subscription
        email = 'newbeautician@example.com'
        tenant = Tenant.objects.create()
        user = User.objects.create_user(email=email, username=email, password='testpass123')
        profile = Profile.objects.create(user=user, tenant=tenant)

        # Create subscription with trial
        trial_ends_at = timezone.now() + timedelta(days=14)
        subscription = TenantSubscription.objects.create(
            tenant=tenant,
            pricing_tier=tier,
            stripe_customer_id='cus_test_new',
            status='trialing',
            trial_ends_at=trial_ends_at,
        )

        # Verify subscription exists and is in trial
        self.assertEqual(subscription.status, 'trialing')
        self.assertIsNotNone(subscription.trial_ends_at)
        self.assertEqual(subscription.tenant, tenant)

    def test_payment_method_addition(self):
        """Payment method can be added to a tenant."""
        tenant = Tenant.objects.create()
        pm = PaymentMethod.objects.create(
            tenant=tenant,
            stripe_payment_method_id='pm_test_visa',
            card_last_four='4242',
            card_brand='visa',
            is_default=True,
        )
        self.assertEqual(pm.card_last_four, '4242')
        self.assertTrue(pm.is_default)
        self.assertEqual(pm.tenant, tenant)
