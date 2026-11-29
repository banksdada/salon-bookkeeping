from django.views.generic import TemplateView
from django.http import HttpResponseForbidden
from django.core.exceptions import ObjectDoesNotExist
from apps.frontend.utils import TenantMixin
from apps.salon.models import Transaction, HMRCCategory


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
