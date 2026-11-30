from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction as db_transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, TemplateView, UpdateView

from apps.frontend.staff_forms import StaffForm, StaffPaydayForm
from apps.payments.access import WriteRequiresAccessMixin
from apps.salon.expense_categories import STAFF_WAGES_CATEGORY
from apps.salon.models import Expense, Staff, StaffCostPart

PART_LABELS = {
    StaffCostPart.WAGES: 'Gross pay',
    StaffCostPart.EMPLOYER_NI: 'Employer NI',
    StaffCostPart.PENSION: 'Pension',
}


def _tenant(request):
    return request.user.profile.tenant


class StaffListView(LoginRequiredMixin, TemplateView):
    template_name = 'authenticated/staff/list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['staff_list'] = Staff.objects.filter(tenant=_tenant(self.request))
        return context


class StaffFormMixin:
    model = Staff
    form_class = StaffForm
    template_name = 'authenticated/staff/form.html'
    success_url = reverse_lazy('frontend:staff_list')

    def get_queryset(self):
        return Staff.objects.filter(tenant=_tenant(self.request))


class StaffCreateView(LoginRequiredMixin, WriteRequiresAccessMixin, StaffFormMixin, CreateView):
    def form_valid(self, form):
        form.instance.tenant = _tenant(self.request)
        return super().form_valid(form)


class StaffUpdateView(LoginRequiredMixin, WriteRequiresAccessMixin, StaffFormMixin, UpdateView):
    pass


class StaffDeleteView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request, pk):
        staff = get_object_or_404(Staff, tenant=_tenant(request), pk=pk)
        if staff.expenses.exists():
            messages.error(request, f'{staff.name} has paydays recorded, so cannot be deleted. Make them inactive instead.')
        else:
            staff.delete()
        return redirect('frontend:staff_list')


class StaffPaydayView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    template_name = 'authenticated/staff/payday.html'

    def get(self, request):
        initial = {}
        if request.GET.get('staff'):
            initial['staff'] = request.GET['staff']
        form = StaffPaydayForm(tenant=_tenant(request), initial=initial)
        return render(request, self.template_name, {'form': form})

    def post(self, request):
        tenant = _tenant(request)
        form = StaffPaydayForm(request.POST, tenant=tenant)
        if not form.is_valid():
            return render(request, self.template_name, {'form': form})
        staff = form.cleaned_data['staff']
        with db_transaction.atomic():
            for part, amount in form.cleaned_data['amounts'].items():
                Expense.objects.create(
                    tenant=tenant, staff=staff, staff_cost_part=part, amount=amount,
                    date=form.cleaned_data['date'], category=STAFF_WAGES_CATEGORY,
                    description=' - '.join(filter(None, [
                        staff.name, PART_LABELS[part], form.cleaned_data['description']])),
                )
        messages.success(request, f'Payday recorded for {staff.name}.')
        return redirect(reverse('frontend:staff_list'))
