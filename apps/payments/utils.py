import stripe
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from apps.payments.models import PricingTier, TenantSubscription

stripe.api_key = settings.STRIPE_SECRET_KEY


def create_stripe_customer(tenant, email):
    """Create a Stripe customer for the tenant."""
    customer = stripe.Customer.create(email=email)
    return customer.id


def create_subscription_with_trial(customer_id, price_id, trial_days=7):
    """Create subscription with trial period."""
    subscription = stripe.Subscription.create(
        customer=customer_id,
        items=[{'price': price_id}],
        trial_period_days=trial_days,
    )
    return subscription


def charge_subscription(subscription_id):
    """Trigger immediate charge on a trial subscription."""
    stripe.Subscription.modify(subscription_id, trial_end='now')


def create_subscription_on_signup(tenant, email, pricing_tier_name='Full Chair', trial_days=7):
    """Create a trial subscription when a user signs up."""
    # Create Stripe customer
    stripe_customer_id = create_stripe_customer(tenant, email)

    # Get the pricing tier
    try:
        tier = PricingTier.objects.get(name=pricing_tier_name)
    except PricingTier.DoesNotExist:
        # Fallback to Full Chair if tier doesn't exist
        tier = PricingTier.objects.get(name='Full Chair')

    # Start the Stripe subscription on the tier's price, so Stripe bills after the trial
    stripe_subscription = create_subscription_with_trial(stripe_customer_id, tier.stripe_price_id,
                                                         trial_days=trial_days)
    trial_ends_at = timezone.now() + timedelta(days=trial_days)
    subscription = TenantSubscription.objects.create(
        tenant=tenant,
        pricing_tier=tier,
        stripe_customer_id=stripe_customer_id,
        stripe_subscription_id=stripe_subscription.id,
        status='trialing',
        trial_ends_at=trial_ends_at,
    )

    return subscription
