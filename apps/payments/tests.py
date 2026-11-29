from django.test import TestCase
from apps.payments.models import PricingTier, TenantSubscription, PaymentMethod, Invoice, SubscriptionUsage
from apps.tenants.models import Tenant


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
