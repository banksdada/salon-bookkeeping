from django.db import models
from apps.core.models import TenantModel
from apps.tenants.models import Tenant


class PricingTier(models.Model):
    """Subscription pricing tiers. The app currently has one: Full Chair (£31.50 a month)."""
    name = models.CharField(max_length=50)  # Full Chair
    price_per_month = models.DecimalField(max_digits=10, decimal_places=2)  # £31.50 a month
    stripe_product_id = models.CharField(max_length=255, unique=True)
    stripe_price_id = models.CharField(max_length=255, unique=True)
    features = models.TextField(blank=True)  # JSON or plain text feature list
    usage_limits = models.JSONField(default=dict, blank=True)  # {transactions_per_month: 500, etc.}
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.name} - £{self.price_per_month}/month'

    class Meta:
        ordering = ['price_per_month']


class TenantSubscription(TenantModel):
    """Tracks subscription status for each tenant."""
    pricing_tier = models.ForeignKey(PricingTier, on_delete=models.PROTECT)
    stripe_customer_id = models.CharField(max_length=255, unique=True)
    stripe_subscription_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    status = models.CharField(
        max_length=50,
        choices=[
            ('trialing', 'Trialing'),
            ('active', 'Active'),
            ('past_due', 'Past Due'),
            ('canceled', 'Canceled'),
        ],
        default='trialing',
    )
    trial_ends_at = models.DateTimeField(null=True, blank=True)
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.tenant.name} - {self.status} ({self.pricing_tier.name})'

    class Meta:
        ordering = ['-created_at']


class PaymentMethod(TenantModel):
    """Saved payment methods (cards) for each tenant."""
    stripe_payment_method_id = models.CharField(max_length=255, unique=True)
    card_last_four = models.CharField(max_length=4)
    card_brand = models.CharField(max_length=50)  # visa, mastercard, etc.
    is_default = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.card_brand} ****{self.card_last_four}'

    class Meta:
        ordering = ['-is_default', '-created_at']


class Invoice(TenantModel):
    """Invoices from Stripe for each tenant."""
    stripe_invoice_id = models.CharField(max_length=255, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=50)  # draft, open, paid, void, uncollectible
    paid_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Invoice {self.stripe_invoice_id} - £{self.amount} ({self.status})'

    class Meta:
        ordering = ['-created_at']


class SubscriptionUsage(TenantModel):
    """Monthly usage metrics for capacity tracking."""
    pricing_tier = models.ForeignKey(PricingTier, on_delete=models.PROTECT)
    year_month = models.CharField(max_length=7)  # YYYY-MM
    transaction_count = models.IntegerField(default=0)
    report_downloads = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.tenant.name} - {self.year_month}: {self.transaction_count} transactions'

    class Meta:
        ordering = ['-year_month']
        unique_together = ('tenant', 'year_month')


class WebhookEvent(models.Model):
    """Audit log and idempotency guard for processed Stripe events."""

    event_id = models.CharField(max_length=255, unique=True)
    event_type = models.CharField(max_length=100)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='webhook_events',
    )
    payload = models.JSONField(default=dict)
    status = models.CharField(
        max_length=20,
        choices=[('processed', 'Processed'), ('failed', 'Failed')],
        default='processed',
    )
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.event_type} ({self.event_id})'

    class Meta:
        ordering = ['-created_at']
