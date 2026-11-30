from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction as db_transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, ListView

from apps.frontend.bill_forms import BillForm, BillPayForm
from apps.payments.access import WriteRequiresAccessMixin
from apps.salon.models import Bill, Expense


def _tenant(request):
    return request.user.profile.tenant


class BillListView(LoginRequiredMixin, ListView):
    model = Bill
    template_name = 'authenticated/bills/list.html'
    context_object_name = 'bills'

    def get_queryset(self):
        return Bill.objects.filter(tenant=_tenant(self.request))


class BillCreateView(LoginRequiredMixin, WriteRequiresAccessMixin, CreateView):
    model = Bill
    form_class = BillForm
    template_name = 'authenticated/bills/form.html'
    success_url = reverse_lazy('frontend:bill_list')

    def form_valid(self, form):
        form.instance.tenant = _tenant(self.request)
        return super().form_valid(form)


class BillPayView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    template_name = 'authenticated/bills/pay.html'

    def get(self, request, pk):
        bill = get_object_or_404(Bill, tenant=_tenant(request), pk=pk)
        return render(request, self.template_name, {'bill': bill, 'form': BillPayForm()})

    def post(self, request, pk):
        bill = get_object_or_404(Bill, tenant=_tenant(request), pk=pk)
        if bill.status == 'PAID':
            messages.info(request, 'This bill is already paid.')
            return redirect('frontend:bill_list')
        form = BillPayForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {'bill': bill, 'form': form})
        with db_transaction.atomic():
            # Lock the bill row so two pay clicks can't both create an expense.
            bill = Bill.objects.select_for_update().get(pk=bill.pk)
            if bill.status == 'PAID':
                return redirect('frontend:bill_list')
            expense = Expense.objects.create(
                tenant=bill.tenant, category=bill.category, amount=bill.amount,
                date=form.cleaned_data['paid_date'],
                description=' - '.join(filter(None, [bill.supplier, bill.description])))
            bill.status = 'PAID'
            bill.paid_date = form.cleaned_data['paid_date']
            bill.expense = expense
            bill.save(update_fields=['status', 'paid_date', 'expense'])
        messages.success(request, f'{bill.supplier} marked as paid.')
        return redirect('frontend:bill_list')


class BillDeleteView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request, pk):
        bill = get_object_or_404(Bill, tenant=_tenant(request), pk=pk)
        if bill.status == 'PAID':
            messages.error(request, 'A paid bill is part of your records, so it cannot be deleted.')
        else:
            bill.delete()
        return redirect('frontend:bill_list')
