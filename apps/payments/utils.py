import stripe
from django.conf import settings

stripe.api_key = settings.STRIPE_SECRET_KEY


def create_stripe_customer(tenant, email):
    """Create a Stripe customer for the tenant."""
    customer = stripe.Customer.create(email=email)
    return customer.id


def create_subscription_with_trial(customer_id, price_id, trial_days=14):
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
