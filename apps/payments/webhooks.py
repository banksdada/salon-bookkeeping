import logging
from datetime import datetime

import stripe
from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.payments.models import (
    Invoice,
    PaymentMethod,
    PricingTier,
    TenantSubscription,
    WebhookEvent,
)

logger = logging.getLogger(__name__)


def value(obj, key, default=None):
    """Read a field from a Stripe object whether it is dict-like or attribute-based."""
    if obj is None:
        return default
    try:
        result = obj[key]
    except (KeyError, TypeError, IndexError):
        result = getattr(obj, key, default)
    return default if result is None else result


def timestamp(value_ts):
    if not value_ts:
        return None
    return datetime.fromtimestamp(int(value_ts))


def amount(value_amount):
    if value_amount is None:
        return None
    return round(int(value_amount) / 100, 2)


def tenant_for_customer(customer_id):
    if not customer_id:
        return None, None
    subscription = TenantSubscription.objects.filter(
        stripe_customer_id=customer_id
    ).first()
    return subscription, (subscription.tenant if subscription else None)


def subscription_for_event(obj):
    subscription_id = value(obj, 'id')
    subscription = TenantSubscription.objects.filter(
        stripe_subscription_id=subscription_id
    ).first()
    if subscription:
        return subscription
    customer_id = value(obj, 'customer')
    return TenantSubscription.objects.filter(stripe_customer_id=customer_id).first()


def tier_for_price(price_id):
    if not price_id:
        return None
    return PricingTier.objects.filter(stripe_price_id=price_id).first()


def price_id_from_subscription(obj):
    items = value(obj, 'items', {}) or {}
    data = value(items, 'data', []) or []
    if data:
        return value(value(data[0], 'price', {}) or {}, 'id')
    return None


def handle_customer_created(customer, tenant):
    logger.info('Stripe customer created: %s', value(customer, 'id'))


def handle_customer_updated(customer, tenant):
    logger.info('Stripe customer updated: %s', value(customer, 'id'))


def handle_customer_deleted(customer, tenant):
    subscription, _ = tenant_for_customer(value(customer, 'id'))
    if subscription:
        subscription.status = 'canceled'
        subscription.save(update_fields=['status', 'updated_at'])


def handle_subscription_created(subscription, tenant):
    local = subscription_for_event(subscription)
    if not local:
        logger.warning('No local subscription for %s', value(subscription, 'id'))
        return
    local.stripe_subscription_id = value(subscription, 'id')
    local.status = value(subscription, 'status', 'trialing')
    local.current_period_start = timestamp(value(subscription, 'current_period_start'))
    local.current_period_end = timestamp(value(subscription, 'current_period_end'))
    tier = tier_for_price(price_id_from_subscription(subscription))
    if tier:
        local.pricing_tier = tier
    local.save()


def handle_subscription_updated(subscription, tenant):
    local = subscription_for_event(subscription)
    if not local:
        logger.warning('No local subscription for %s', value(subscription, 'id'))
        return
    local.status = value(subscription, 'status', local.status)
    local.cancel_at_period_end = bool(value(subscription, 'cancel_at_period_end', False))
    local.current_period_start = timestamp(value(subscription, 'current_period_start'))
    local.current_period_end = timestamp(value(subscription, 'current_period_end'))
    tier = tier_for_price(price_id_from_subscription(subscription))
    if tier:
        local.pricing_tier = tier
    local.save()


def handle_subscription_deleted(subscription, tenant):
    local = subscription_for_event(subscription)
    if local:
        local.status = 'canceled'
        local.save(update_fields=['status', 'updated_at'])


def upsert_invoice(invoice, tenant, status):
    invoice_id = value(invoice, 'id')
    if not invoice_id:
        return None

    local = Invoice.objects.filter(stripe_invoice_id=invoice_id).first()
    if local is None and tenant is None:
        logger.warning('Ignoring invoice %s: no local tenant for this customer', invoice_id)
        return None
    if local is None:
        local = Invoice.objects.create(
            stripe_invoice_id=invoice_id,
            tenant=tenant,
            amount=amount(value(invoice, 'amount_due')) or 0,
            status=status,
        )
    if tenant and local.tenant_id != tenant.pk:
        logger.error('Refusing to move invoice %s to another tenant', invoice_id)
        return local

    local.status = status
    local.amount = amount(value(invoice, 'amount_paid') or value(invoice, 'amount_due')) or local.amount
    due_date = value(invoice, 'due_date')
    if due_date:
        local.due_date = datetime.fromtimestamp(int(due_date)).date()
    if status == 'paid' and not local.paid_at:
        transitions = value(invoice, 'status_transitions', {}) or {}
        paid_at = transitions.get('paid_at') if hasattr(transitions, 'get') else None
        local.paid_at = timestamp(paid_at) or timezone.now()
    local.save()
    return local


def handle_invoice_created(invoice, tenant):
    upsert_invoice(invoice, tenant, value(invoice, 'status', 'draft'))


def handle_invoice_updated(invoice, tenant):
    upsert_invoice(invoice, tenant, value(invoice, 'status', 'open'))


def handle_invoice_payment_succeeded(invoice, tenant):
    upsert_invoice(invoice, tenant, 'paid')
    subscription, _ = tenant_for_customer(value(invoice, 'customer'))
    # Stripe creates a £0 invoice when a trial starts. Only real money ends a trial.
    paid_amount = value(invoice, 'amount_paid', 0) or 0
    if subscription and subscription.status == 'past_due' or (
            subscription and subscription.status == 'trialing' and paid_amount > 0):
        subscription.status = 'active'
        subscription.save(update_fields=['status', 'updated_at'])


def handle_charge_dispute_created(dispute, tenant):
    logger.error('Chargeback opened: %s (%s) - admin review required',
                 value(dispute, 'id'), value(dispute, 'amount'))


TRIAL_PAYMENT_FAILED_SUBJECT = 'Your card payment did not go through'
TRIAL_PAYMENT_FAILED_BODY = (
    "Hello,\n\n"
    "The card payment for your {salon} subscription did not go through.\n\n"
    "What to do: please add a card in Settings (billing page) so we can take "
    "payment when your trial ends.\n\n"
    "Your free trial continues as normal, so you can keep using everything "
    "in the meantime.\n\n"
    "Beauty Booked Up"
)


def notify_owner_trial_payment_failed(tenant):
    """Email the salon owner about a failed card payment. Never raises."""
    try:
        profile = tenant.profiles.select_related('user').exclude(user__email='').first()
        if not profile:
            logger.warning('No owner email for tenant %s; trial payment alert not sent', tenant.pk)
            return
        send_mail(
            TRIAL_PAYMENT_FAILED_SUBJECT,
            TRIAL_PAYMENT_FAILED_BODY.format(salon=tenant.name),
            settings.DEFAULT_FROM_EMAIL,
            [profile.user.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception('Could not send trial payment alert for tenant %s',
                         getattr(tenant, 'pk', None))


def handle_invoice_payment_failed(invoice, tenant):
    upsert_invoice(invoice, tenant, 'uncollectible')
    subscription, sub_tenant = tenant_for_customer(value(invoice, 'customer'))
    if subscription and subscription.status == 'trialing':
        # Trial continues; just warn the owner.
        notify_owner_trial_payment_failed(tenant or sub_tenant)
    elif subscription:
        subscription.status = 'past_due'
        subscription.save(update_fields=['status', 'updated_at'])
    logger.warning('Payment failed for invoice %s (tenant %s)',
                   value(invoice, 'id'), getattr(tenant, 'pk', None))


def handle_invoice_deleted(invoice, tenant):
    Invoice.objects.filter(stripe_invoice_id=value(invoice, 'id')).delete()


def handle_payment_intent_succeeded(intent, tenant):
    logger.info('Payment intent succeeded: %s', value(intent, 'id'))


def handle_payment_intent_payment_failed(intent, tenant):
    logger.warning('Payment intent failed: %s', value(intent, 'id'))


def handle_payment_method_attached(payment_method, tenant):
    pm_id = value(payment_method, 'id')
    if not pm_id or not tenant:
        return
    card = value(payment_method, 'card', {}) or {}
    PaymentMethod.objects.update_or_create(
        stripe_payment_method_id=pm_id,
        defaults={
            'tenant': tenant,
            'card_last_four': value(card, 'last4', '0000'),
            'card_brand': value(card, 'brand', 'unknown'),
        },
    )


def handle_payment_method_detached(payment_method, tenant):
    PaymentMethod.objects.filter(
        stripe_payment_method_id=value(payment_method, 'id')
    ).delete()


def handle_charge_refunded(charge, tenant):
    logger.warning('Charge refunded: %s (%s)', value(charge, 'id'), amount(value(charge, 'amount_refunded')))


HANDLERS = {
    'customer.created': handle_customer_created,
    'customer.updated': handle_customer_updated,
    'customer.deleted': handle_customer_deleted,
    'customer.subscription.created': handle_subscription_created,
    'customer.subscription.updated': handle_subscription_updated,
    'customer.subscription.deleted': handle_subscription_deleted,
    'invoice.created': handle_invoice_created,
    'invoice.updated': handle_invoice_updated,
    'invoice.payment_succeeded': handle_invoice_payment_succeeded,
    'invoice.payment_failed': handle_invoice_payment_failed,
    'invoice.deleted': handle_invoice_deleted,
    'payment_intent.succeeded': handle_payment_intent_succeeded,
    'payment_intent.payment_failed': handle_payment_intent_payment_failed,
    'payment_method.attached': handle_payment_method_attached,
    'payment_method.detached': handle_payment_method_detached,
    'charge.refunded': handle_charge_refunded,
    'charge.dispute.created': handle_charge_dispute_created,
}


def process_event(event):
    """Dispatch one event, returning 'processed', 'duplicate', 'ignored' or 'failed'."""
    event_id = value(event, 'id')
    event_type = value(event, 'type', '')
    obj = value(value(event, 'data', {}) or {}, 'object', {}) or {}

    if not event_id:
        logger.error('Stripe event without an id was rejected')
        return 'failed'

    try:
        webhook_event, created = WebhookEvent.objects.get_or_create(
            event_id=event_id,
            defaults={
                'event_type': event_type,
                'payload': dict(event) if hasattr(event, 'keys') else {},
            },
        )
    except IntegrityError:
        return 'duplicate'

    if not created and webhook_event.status == 'processed':
        return 'duplicate'

    customer_id = value(obj, 'customer') or value(obj, 'id')
    subscription, tenant = tenant_for_customer(customer_id)
    if subscription is None and event_type.startswith('customer.subscription'):
        subscription = subscription_for_event(obj)
        tenant = subscription.tenant if subscription else None
    if webhook_event.tenant_id != (tenant.pk if tenant else None):
        webhook_event.tenant = tenant
        webhook_event.save(update_fields=['tenant'])

    handler = HANDLERS.get(event_type)
    if not handler:
        logger.info('No handler for Stripe event type %s', event_type)
        webhook_event.status = 'processed'
        webhook_event.save(update_fields=['status'])
        return 'ignored'

    try:
        handler(obj, tenant)
    except Exception as exc:
        logger.exception('Failed to process Stripe event %s (%s)', event_id, event_type)
        webhook_event.status = 'failed'
        webhook_event.error = str(exc)
        webhook_event.save(update_fields=['status', 'error'])
        return 'failed'

    webhook_event.status = 'processed'
    webhook_event.error = ''
    webhook_event.save(update_fields=['status', 'error'])
    return 'processed'


@csrf_exempt
@require_http_methods(['POST'])
def handle_webhook(request):
    """Stripe webhook endpoint: verify signature, then process idempotently."""
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    try:
        event = stripe.Webhook.construct_event(
            request.body, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        return JsonResponse({'error': 'Invalid payload'}, status=400)
    except stripe.error.SignatureVerificationError:
        return JsonResponse({'error': 'Invalid signature'}, status=400)

    result = process_event(event)
    if result == 'failed':
        return JsonResponse({'status': 'failed'}, status=500)
    return JsonResponse({'status': result}, status=200)
