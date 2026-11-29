import stripe
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
from apps.payments.models import TenantSubscription, Invoice
import logging

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(['POST'])
def handle_webhook(request):
    """Handle Stripe webhook events."""
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        return JsonResponse({'error': 'Invalid payload'}, status=400)
    except stripe.error.SignatureVerificationError:
        return JsonResponse({'error': 'Invalid signature'}, status=400)

    # Event handlers (implemented in next tasks)
    if event['type'] == 'customer.subscription.updated':
        handle_subscription_updated(event['data']['object'])
    elif event['type'] == 'invoice.payment_succeeded':
        handle_payment_succeeded(event['data']['object'])
    elif event['type'] == 'invoice.payment_failed':
        handle_payment_failed(event['data']['object'])

    return JsonResponse({'status': 'success'}, status=200)


def handle_subscription_updated(subscription):
    """Handle subscription update (tier change, cancellation, etc.)."""
    logger.info(f'Subscription updated: {subscription.id}')
    # TODO: Update TenantSubscription model


def handle_payment_succeeded(invoice):
    """Handle successful payment."""
    logger.info(f'Payment succeeded: {invoice.id}')
    # TODO: Create Invoice record, update subscription status


def handle_payment_failed(invoice):
    """Handle failed payment."""
    logger.info(f'Payment failed: {invoice.id}')
    # TODO: Send email alert, mark subscription as past_due
