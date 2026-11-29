from django.views.generic import ListView, CreateView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from apps.core.mixins import TenantMixin
from .models import PaymentMethod
from .forms import PaymentMethodForm
import stripe
from django.conf import settings

stripe.api_key = settings.STRIPE_SECRET_KEY


class PaymentMethodListView(LoginRequiredMixin, TenantMixin, ListView):
    """List all payment methods for a tenant."""
    model = PaymentMethod
    template_name = 'authenticated/payments/list.html'
    context_object_name = 'payment_methods'
    paginate_by = 10

    def get_queryset(self):
        return PaymentMethod.objects.filter(tenant=self.request.tenant)


class PaymentMethodCreateView(LoginRequiredMixin, TenantMixin, CreateView):
    """Add a new payment method via Stripe SetupIntent."""
    model = PaymentMethod
    form_class = PaymentMethodForm
    template_name = 'authenticated/payments/create.html'
    success_url = reverse_lazy('payments:method-list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # In a real implementation, the view would process
        # SetupIntent confirmation results here
        kwargs['stripe_payment_method_id'] = self.request.POST.get('stripe_payment_method_id')
        kwargs['card_last_four'] = self.request.POST.get('card_last_four')
        kwargs['card_brand'] = self.request.POST.get('card_brand')
        return kwargs

    def form_valid(self, form):
        form.instance.tenant = self.request.tenant
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Create a SetupIntent for client-side card capture
        try:
            setup_intent = stripe.SetupIntent.create(
                usage='off_session',
                customer=self.request.tenant.subscription.stripe_customer_id,
            )
            context['client_secret'] = setup_intent.client_secret
        except (AttributeError, stripe.error.StripeError):
            context['client_secret'] = None
        return context


class PaymentMethodUpdateView(LoginRequiredMixin, TenantMixin, UpdateView):
    """Update payment method (e.g., set as default)."""
    model = PaymentMethod
    form_class = PaymentMethodForm
    template_name = 'authenticated/payments/update.html'
    success_url = reverse_lazy('payments:method-list')

    def get_queryset(self):
        return PaymentMethod.objects.filter(tenant=self.request.tenant)

    def form_valid(self, form):
        # If marking as default, unmark others
        if form.cleaned_data.get('is_default'):
            PaymentMethod.objects.filter(
                tenant=self.request.tenant,
                is_default=True
            ).exclude(pk=self.object.pk).update(is_default=False)
        return super().form_valid(form)
