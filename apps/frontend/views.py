from django.views.generic import TemplateView, ListView, CreateView
from django.http import HttpResponseForbidden
from django.urls import reverse_lazy
from django.core.exceptions import ObjectDoesNotExist
from apps.frontend.utils import TenantMixin
from apps.frontend.forms import TransactionForm, ExpenseForm
from apps.salon.models import Transaction, Expense, HMRCCategory


class DashboardView(TenantMixin, TemplateView):
    template_name = 'authenticated/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # TenantMixin.get_context_data may return None for missing profile
        if context is None:
            return None

        try:
            tenant = self.request.user.profile.tenant
        except ObjectDoesNotExist:
            # This should have been caught by dispatch, but as a safeguard
            return None

        # Calculate totals for dashboard
        transactions = Transaction.objects.filter(tenant=tenant)

        # Sum income transactions
        income_transactions = transactions.filter(transaction_type='INCOME')
        total_income = sum(t.amount for t in income_transactions)

        # Sum expense transactions
        expense_transactions = transactions.filter(transaction_type='EXPENSE')
        total_expenses = sum(e.amount for e in expense_transactions)

        context['total_income'] = total_income
        context['total_expenses'] = total_expenses
        context['net_profit'] = total_income - total_expenses
        context['recent_transactions'] = transactions[:10]

        return context


class TransactionListView(TenantMixin, ListView):
    model = Transaction
    template_name = 'authenticated/transactions/list.html'
    context_object_name = 'transactions'
    paginate_by = 25

    def get_queryset(self):
        tenant = self.request.user.profile.tenant
        return Transaction.objects.filter(tenant=tenant).order_by('-date')


class TransactionCreateView(TenantMixin, CreateView):
    model = Transaction
    form_class = TransactionForm
    template_name = 'authenticated/transactions/create.html'
    success_url = reverse_lazy('frontend:transaction_list')

    def form_valid(self, form):
        form.instance.tenant = self.request.user.profile.tenant
        form.instance.beautician = self.request.user
        return super().form_valid(form)


class ExpenseListView(TenantMixin, ListView):
    model = Expense
    template_name = 'authenticated/expenses/list.html'
    context_object_name = 'expenses'
    paginate_by = 25

    def get_queryset(self):
        tenant = self.request.user.profile.tenant
        return Expense.objects.filter(tenant=tenant).order_by('-date')


class ExpenseCreateView(TenantMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'authenticated/expenses/create.html'
    success_url = reverse_lazy('frontend:expense_list')

    def form_valid(self, form):
        form.instance.tenant = self.request.user.profile.tenant
        return super().form_valid(form)
