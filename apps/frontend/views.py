import logging
from decimal import Decimal
import mimetypes
from django.http import FileResponse, Http404
from django.conf import settings
from django.shortcuts import get_object_or_404
from django.views import View
from datetime import timedelta
from uuid import uuid4

import stripe
from django.shortcuts import redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView
from django.core.cache import cache
from django.utils import timezone
from django.views.generic import TemplateView, ListView, CreateView, UpdateView, FormView
from django.http import HttpResponse, HttpResponseForbidden
from django.urls import reverse_lazy
from django.contrib.auth.models import User
from django.core.exceptions import ObjectDoesNotExist
from apps.frontend.utils import TenantMixin
from apps.payments.access import WriteRequiresAccessMixin, recent_only
from apps.frontend.email_confirmation import send_confirmation_email
from apps.frontend import signup_protection
from apps.frontend.forms import SignupForm, TransactionForm, ExpenseForm, AccountDeleteForm
from apps.frontend.legal import TERMS_VERSION
from apps.core.models import Profile
from apps.payments.models import PricingTier, TenantSubscription
from apps.payments.utils import create_subscription_on_signup
from apps.salon.models import Transaction, TransactionService, Expense, HMRCCategory
from django.db import transaction as db_transaction
from apps.salon.utils import create_default_hmrc_categories
from apps.salon.catalogue import bookable_services, create_default_catalogue, parse_service_lines
from apps.tenants.models import Tenant


class TermsView(TemplateView):
    template_name = 'legal/terms.html'

    def get_context_data(self, **kwargs):
        return super().get_context_data(terms_version=TERMS_VERSION, **kwargs)


class PrivacyView(TemplateView):
    template_name = 'legal/privacy.html'

    def get_context_data(self, **kwargs):
        return super().get_context_data(terms_version=TERMS_VERSION, **kwargs)


class HelpView(LoginRequiredMixin, TemplateView):
    """Plain-language guide, written as user stories."""
    template_name = 'authenticated/help.html'


class HelpSearchMissView(LoginRequiredMixin, View):
    """Records a help search that found nothing. Stores the words only, never who searched."""
    http_method_names = ['post']

    def post(self, request, *args, **kwargs):
        from apps.frontend.help_search_log import record_miss
        record_miss(request.POST.get('q', ''))
        return HttpResponse(status=204)


class DashboardView(TenantMixin, TemplateView):
    template_name = 'authenticated/dashboard.html'

    def get_context_data(self, **kwargs):
        # TenantMixin.dispatch already returns 403 for users without a profile,
        # so the profile and context are always present here.
        context = super().get_context_data(**kwargs)
        tenant = context['tenant']

        # Totals are cached per salon and refresh when a transaction or expense changes.
        from apps.frontend.dashboard_totals import dashboard_totals
        context.update(dashboard_totals(tenant, timezone.now().date()))
        transactions = Transaction.objects.filter(tenant=tenant)
        context['recent_transactions'] = transactions[:10]
        context['greeting_name'] = (
            self.request.user.first_name or self.request.user.username.split('@')[0]
        )

        return context


class TransactionListView(TenantMixin, ListView):
    model = Transaction
    template_name = 'authenticated/transactions/list.html'
    context_object_name = 'transactions'
    paginate_by = 25

    def get_queryset(self):
        tenant = self.request.user.profile.tenant
        return recent_only(Transaction.objects.filter(tenant=tenant), 'date', self.request).order_by('-date')


class TransactionCreateView(WriteRequiresAccessMixin, TenantMixin, CreateView):
    model = Transaction
    form_class = TransactionForm
    template_name = 'authenticated/transactions/create.html'
    success_url = reverse_lazy('frontend:transaction_list')

    def get_context_data(self, **kwargs):
        from apps.frontend.categories import popular_categories
        from apps.salon.models import ServiceGroup
        tenant = self.request.user.profile.tenant
        context = super().get_context_data(**kwargs)
        context['popular_categories'] = popular_categories(tenant)
        context['service_options'] = bookable_services(tenant)
        context['service_groups'] = [
            {'id': group.pk, 'name': group.name}
            for group in ServiceGroup.objects.filter(tenant=tenant, is_hidden=False)
        ]
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['tenant'] = self.request.user.profile.tenant
        if self.request.method == 'POST' and self.request.POST.get('transaction_type') == 'INCOME':
            # The amount for a booking is the total of its services, worked out on the server.
            lines, error = parse_service_lines(self.request.POST, self.request.user.profile.tenant)
            if lines and not error:
                data = self.request.POST.copy()
                data['amount'] = f'{sum(price for _, price in lines):.2f}'
                kwargs['data'] = data
        return kwargs

    def form_valid(self, form):
        tenant = self.request.user.profile.tenant
        lines, error = [], ''
        if form.cleaned_data.get('transaction_type') == 'INCOME':
            lines, error = parse_service_lines(self.request.POST, tenant)
        if error:
            form.add_error(None, error)
            return self.form_invalid(form)
        if lines:
            form.instance.amount = sum(price for _, price in lines)
        form.instance.tenant = tenant
        form.instance.beautician = self.request.user
        with db_transaction.atomic():
            response = super().form_valid(form)
            for service, price in lines:
                TransactionService.objects.create(
                    tenant=tenant, transaction=self.object, service=service,
                    service_name=service.name, group_name=service.group.name if service.group else '',
                    price_charged=price)
        return response


class ExpenseListView(TenantMixin, ListView):
    model = Expense
    template_name = 'authenticated/expenses/list.html'
    context_object_name = 'expenses'
    paginate_by = 25

    def get_queryset(self):
        tenant = self.request.user.profile.tenant
        return recent_only(Expense.objects.filter(tenant=tenant), 'date', self.request).order_by('-date')


class ExpenseCreateView(WriteRequiresAccessMixin, TenantMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'authenticated/expenses/create.html'
    success_url = reverse_lazy('frontend:expense_list')

    def get_context_data(self, **kwargs):
        from apps.frontend.categories import popular_categories
        context = super().get_context_data(**kwargs)
        context['popular_categories'] = popular_categories(self.request.user.profile.tenant)
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['tenant'] = self.request.user.profile.tenant
        return kwargs

    def form_valid(self, form):
        form.instance.tenant = self.request.user.profile.tenant
        return super().form_valid(form)


class SettingsView(TenantMixin, TemplateView):
    template_name = 'authenticated/settings.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context['user_email'] = user.email
        context['user_name'] = user.get_full_name() or user.username
        try:
            context['profile'] = user.profile
        except Profile.DoesNotExist:
            context['profile'] = None
        return context


class AccountUpdateView(TenantMixin, UpdateView):
    model = User
    fields = ['first_name', 'last_name', 'email']
    template_name = 'authenticated/account_update.html'
    success_url = reverse_lazy('frontend:settings')

    def get_object(self):
        return self.request.user


logger = logging.getLogger(__name__)
SIGNUP_TIER_NAME = 'Full Chair'


class SignupView(FormView):
    """Create a tenant, user, profile and 7-day trial subscription together."""

    template_name = 'registration/signup.html'
    form_class = SignupForm
    success_url = reverse_lazy('signup_check_email')

    def post(self, request, *args, **kwargs):
        if signup_protection.register_attempt_and_check_limit(request):
            form = self.get_form()
            form.add_error(None, signup_protection.RATE_LIMITED_MESSAGE)
            return self.form_invalid(form)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        email = form.cleaned_data['email']
        try:
            # All or nothing: if Stripe cannot set up billing, no account is left behind.
            with db_transaction.atomic():
                tenant = Tenant.objects.create(
                    name=form.cleaned_data['salon_name'],
                    slug=f"{email.split('@')[0]}-{uuid4().hex[:8]}",
                )
                user = User.objects.create_user(
                    username=email,
                    email=email,
                    password=form.cleaned_data['password'],
                    is_active=False,
                )
                Profile.objects.create(
                    user=user, tenant=tenant,
                    terms_version=TERMS_VERSION, terms_accepted_at=timezone.now(),
                )
                tier, _ = PricingTier.objects.get_or_create(
                    name=SIGNUP_TIER_NAME,
                    defaults={
                        'price_per_month': Decimal('31.50'),
                        'stripe_product_id': settings.STRIPE_PRODUCT_ID,
                        'stripe_price_id': settings.STRIPE_PRICE_ID,
                    },
                )
                create_subscription_on_signup(tenant, email, tier.name)
        except stripe.error.StripeError as error:
            logger.error('Sign-up could not set up Stripe billing: %s', error)
            form.add_error(None, "We couldn't set up your subscription just now. Nothing has been created, "
                                 "so please try again in a few minutes.")
            return self.form_invalid(form)

        create_default_hmrc_categories(tenant)
        create_default_catalogue(tenant)
        send_confirmation_email(self.request, user)
        return super().form_valid(form)


class AccountDeleteView(LoginRequiredMixin, FormView):
    template_name = 'authenticated/account/delete.html'
    form_class = AccountDeleteForm
    success_url = reverse_lazy('frontend:account_closed')

    def form_valid(self, form):
        from django.contrib.auth import logout
        from apps.frontend.account_closure import close_account
        tenant = self.request.user.profile.tenant
        billing_ok = close_account(tenant)
        logout(self.request)
        if not billing_ok:
            self.request.session['closure_billing_failed'] = True
        return redirect(self.success_url)


class AccountClosedView(TemplateView):
    template_name = 'authenticated/account/closed.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['billing_failed'] = self.request.session.pop('closure_billing_failed', False)
        return context


class ReceiptView(LoginRequiredMixin, View):
    """Shows a receipt to the salon that owns it only. Not a public file."""

    def get(self, request, pk):
        expense = get_object_or_404(Expense, tenant=request.user.profile.tenant, pk=pk)
        if not expense.receipt:
            raise Http404
        content_type = mimetypes.guess_type(expense.receipt.name)[0] or 'application/octet-stream'
        return FileResponse(expense.receipt.open('rb'), content_type=content_type)


class DataExportView(LoginRequiredMixin, View):
    """Lets a salon download everything it holds about its business."""

    def get(self, request):
        from apps.frontend.data_export import export_zip
        response = HttpResponse(export_zip(request.user.profile.tenant), content_type='application/zip')
        response['Content-Disposition'] = 'attachment; filename="beauty-booked-up-export.zip"'
        return response


class ThrottledLoginView(LoginView):
    """Login with a failed-attempt lockout (global_test.md #3).

    5 failures for the same username+IP within 15 minutes locks further
    attempts until the window expires. Counters live in the cache
    (Redis in production per settings.CACHES). A successful login
    clears the counter.
    """

    MAX_FAILURES = 5
    WINDOW_SECONDS = 15 * 60

    def _key(self):
        username = (self.request.POST.get("username") or "").strip().lower()
        ip = self.request.META.get("REMOTE_ADDR", "")
        return f"login-failures:{username}|{ip}"

    def dispatch(self, request, *args, **kwargs):
        if request.method == "POST" and cache.get(self._key(), 0) >= self.MAX_FAILURES:
            from django.contrib.auth.forms import AuthenticationForm

            form = AuthenticationForm(request, data=request.POST)
            form.add_error(
                None,
                "Too many failed attempts. Please try again in a few minutes.",
            )
            return self.render_to_response(self.get_context_data(form=form))
        return super().dispatch(request, *args, **kwargs)

    def form_invalid(self, form):
        key = self._key()
        cache.set(key, cache.get(key, 0) + 1, timeout=self.WINDOW_SECONDS)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(self._key())
        return super().form_valid(form)
