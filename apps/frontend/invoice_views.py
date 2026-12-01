from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction as db_transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import ListView

from django.utils import timezone

from apps.frontend.invoice_forms import ClientInvoiceForm, ClientInvoiceLineFormSet
from apps.payments.access import WriteRequiresAccessMixin
from apps.salon.models import BusinessProfile, ClientInvoice, Transaction, TransactionType


def _tenant(request):
    return request.user.profile.tenant


class PaidDateForm(forms.Form):
    paid_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))


class InvoiceListView(LoginRequiredMixin, ListView):
    template_name = 'authenticated/invoices/list.html'
    context_object_name = 'invoices'

    def get_queryset(self):
        return ClientInvoice.objects.filter(tenant=_tenant(self.request)).prefetch_related('lines')


class InvoiceCreateView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    template_name = 'authenticated/invoices/form.html'

    def get(self, request):
        form = ClientInvoiceForm(initial={'issue_date': timezone.now().date()})
        return self._render(request, form, ClientInvoiceLineFormSet())

    def post(self, request):
        form = ClientInvoiceForm(request.POST)
        formset = ClientInvoiceLineFormSet(request.POST)
        if not (form.is_valid() and formset.is_valid()):
            return self._render(request, form, formset)
        with db_transaction.atomic():
            tenant = _tenant(request)
            invoice = form.save(commit=False)
            invoice.tenant = tenant
            invoice.number = ClientInvoice.next_number(tenant)
            invoice.save()
            formset.instance = invoice
            formset.save()
        messages.success(request, f'ClientInvoice {invoice.reference} created.')
        return redirect('frontend:invoice_list')

    def _render(self, request, form, formset):
        return render(request, self.template_name, {'form': form, 'formset': formset})


class InvoicePrintView(LoginRequiredMixin, View):
    template_name = 'authenticated/invoices/print.html'

    def get(self, request, pk):
        invoice = get_object_or_404(ClientInvoice, tenant=_tenant(request), pk=pk)
        profile = BusinessProfile.objects.filter(tenant=invoice.tenant).first()
        business_name = profile.business_name if profile else invoice.tenant.name
        page_url = request.build_absolute_uri(reverse('frontend:invoice_print', args=[invoice.pk]))
        context = {
            'invoice': invoice,
            'mail_link': invoice.mailto_link(business_name, page_url),
            'email_missing': not invoice.client_email,
            'lines': invoice.lines.all(),
            'business_name': business_name,
            'business_address': profile.address if profile else '',
            'business_phone': profile.phone if profile else '',
            'business_email': profile.email if profile else '',
            'bank_details': profile.bank_details if profile else '',
        }
        return render(request, self.template_name, context)


class InvoicePayView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    template_name = 'authenticated/invoices/pay.html'

    def get(self, request, pk):
        invoice = get_object_or_404(ClientInvoice, tenant=_tenant(request), pk=pk)
        return render(request, self.template_name, {'invoice': invoice, 'form': PaidDateForm()})

    def post(self, request, pk):
        invoice = get_object_or_404(ClientInvoice, tenant=_tenant(request), pk=pk)
        form = PaidDateForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {'invoice': invoice, 'form': form})
        with db_transaction.atomic():
            # Lock the invoice row so two clicks can't both record income.
            invoice = ClientInvoice.objects.select_for_update().get(pk=invoice.pk)
            if invoice.status == 'PAID':
                return redirect('frontend:invoice_list')
            paid_date = form.cleaned_data['paid_date']
            txn = Transaction.objects.create(
                tenant=invoice.tenant, beautician=request.user,
                transaction_type=TransactionType.INCOME, amount=invoice.total, date=paid_date,
                description=f'{invoice.reference} - {invoice.client_name}')
            invoice.status = 'PAID'
            invoice.paid_date = paid_date
            invoice.transaction = txn
            invoice.save(update_fields=['status', 'paid_date', 'transaction'])
        messages.success(request, f'{invoice.reference} marked as paid.')
        return redirect('frontend:invoice_list')


class InvoiceDeleteView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request, pk):
        invoice = get_object_or_404(ClientInvoice, tenant=_tenant(request), pk=pk)
        if invoice.status == 'PAID':
            messages.error(request, 'A paid invoice is part of your records, so it cannot be deleted.')
        else:
            invoice.delete()
        return redirect('frontend:invoice_list')
