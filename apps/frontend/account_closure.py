"""Close a salon account: stop billing, block logins, keep financial records.

Financial records are kept (not erased) because HMRC expects them to be
retained for several years. The Privacy Policy describes this.
"""
import logging

import stripe
from django.utils import timezone

from apps.payments.models import TenantSubscription

logger = logging.getLogger(__name__)
CLOSED_EMAIL_DOMAIN = 'closed.invalid'


def cancel_subscriptions(tenant):
    """Cancel each Stripe subscription. Returns True if every cancel succeeded."""
    all_ok = True
    for sub in TenantSubscription.objects.filter(tenant=tenant):
        if sub.stripe_subscription_id:
            try:
                stripe.Subscription.cancel(sub.stripe_subscription_id)
            except stripe.error.StripeError:
                logger.exception('Could not cancel Stripe subscription for tenant %s', tenant.id)
                all_ok = False
        sub.status = 'canceled'
        sub.save(update_fields=['status'])
    return all_ok


def close_account(tenant):
    """Close the tenant and every login in it. Returns True if billing was cancelled cleanly."""
    billing_ok = cancel_subscriptions(tenant)
    for profile in tenant.profiles.select_related('user'):
        user = profile.user
        user.is_active = False
        user.email = f'closed-{user.id}@{CLOSED_EMAIL_DOMAIN}'
        user.username = user.email
        user.first_name = ''
        user.last_name = ''
        user.set_unusable_password()
        user.save()
    tenant.is_active = False
    tenant.save(update_fields=['is_active'])
    logger.info('Closed tenant %s at %s', tenant.id, timezone.now())
    return billing_ok
