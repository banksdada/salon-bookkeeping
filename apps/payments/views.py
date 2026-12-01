import logging

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, TemplateView

import stripe

from apps.frontend.utils import TenantMixin
from apps.payments.forms import PaymentMethodForm
from apps.payments.models import (
    Invoice, PaymentMethod, SubscriptionUsage, TenantSubscription,
)
from apps.salon.models import Transaction

stripe.api_key = settings.STRIPE_SECRET_KEY

logger = logging.getLogger(__name__)

CARD_SAVE_ERROR = 'We could not save that card. Please try again.'


class PaymentMethodListView(TenantMixin, ListView):
    """List all payment methods for the signed-in tenant."""

    model = PaymentMethod
    template_name = 'authenticated/payments/list.html'
    context_object_name = 'payment_methods'
    paginate_by = 10

    def get_queryset(self):
        return PaymentMethod.objects.filter(
            tenant=self.request.user.profile.tenant
        ).order_by('-is_default', '-created_at')


class PaymentMethodCreateView(TenantMixin, CreateView):
    """Add a card after the client confirms a Stripe SetupIntent."""

    model = PaymentMethod
    form_class = PaymentMethodForm
    template_name = 'authenticated/payments/create.html'
    success_url = reverse_lazy('payments:method-list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.request.method != 'POST':
            return kwargs
        # Never trust card details from the browser: confirm the payment method
        # with Stripe and use Stripe's own values.
        card = self.verify_card(self.request.POST.get('stripe_payment_method_id'))
        if card is None:
            kwargs['card_error'] = CARD_SAVE_ERROR
        else:
            kwargs.update(card)
        return kwargs

    def verify_card(self, payment_method_id):
        """Return Stripe-confirmed card values, or None if the card cannot be trusted."""
        subscription = TenantSubscription.objects.filter(
            tenant=self.request.user.profile.tenant
        ).first()
        customer_id = subscription.stripe_customer_id if subscription else None
        if not payment_method_id or not customer_id:
            return None
        try:
            payment_method = stripe.PaymentMethod.retrieve(payment_method_id)
            if payment_method['customer'] != customer_id:
                logger.warning(
                    'Rejected payment method %s: not attached to the tenant customer',
                    payment_method_id,
                )
                return None
            card = payment_method['card']
            return {
                'stripe_payment_method_id': payment_method_id,
                'card_last_four': card['last4'],
                'card_brand': card['brand'],
            }
        except (stripe.error.StripeError, KeyError, TypeError):
            logger.exception('Could not verify payment method %s with Stripe', payment_method_id)
            return None

    def form_valid(self, form):
        form.instance.tenant = self.request.user.profile.tenant
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if context is None:
            return None

        context['client_secret'] = None
        context['stripe_publishable_key'] = settings.STRIPE_PUBLISHABLE_KEY
        subscription = TenantSubscription.objects.filter(
            tenant=self.request.user.profile.tenant
        ).first()
        if subscription and subscription.stripe_customer_id:
            try:
                setup_intent = stripe.SetupIntent.create(
                    usage='off_session',
                    customer=subscription.stripe_customer_id,
                )
                context['client_secret'] = setup_intent.client_secret
            except stripe.error.StripeError:
                context['client_secret'] = None
        return context


class PaymentMethodUpdateView(TenantMixin, UpdateView):
    """Change a saved card's details, including the default flag."""

    model = PaymentMethod
    form_class = PaymentMethodForm
    template_name = 'authenticated/payments/update.html'
    success_url = reverse_lazy('payments:method-list')

    def get_queryset(self):
        return PaymentMethod.objects.filter(tenant=self.request.user.profile.tenant)

    def form_valid(self, form):
        if form.cleaned_data.get('is_default'):
            PaymentMethod.objects.filter(
                tenant=self.request.user.profile.tenant,
                is_default=True,
            ).exclude(pk=self.object.pk).update(is_default=False)
        return super().form_valid(form)


class SubscriptionAdminView(LoginRequiredMixin, UserPassesTestMixin, TemplateView):
    """Staff-only view of billing status across every tenant."""

    template_name = 'authenticated/admin/subscriptions.html'

    def test_func(self):
        return self.request.user.is_staff

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['subscriptions'] = TenantSubscription.objects.select_related(
            'tenant', 'pricing_tier'
        ).order_by('-created_at')
        context['invoices'] = Invoice.objects.select_related('tenant').order_by(
            '-created_at'
        )[:50]
        context['refunds'] = Transaction.objects.filter(
            transaction_type='REFUND'
        ).select_related('tenant').order_by('-date')[:50]
        context['usage'] = SubscriptionUsage.objects.select_related(
            'tenant', 'pricing_tier'
        ).order_by('-year_month')[:50]
        return context
