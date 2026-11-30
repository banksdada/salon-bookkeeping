from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Max
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, TemplateView, UpdateView

from apps.frontend.service_forms import ServiceForm, ServiceGroupForm
from apps.payments.access import WriteRequiresAccessMixin
from apps.salon.catalogue import service_option
from apps.salon.models import Service, ServiceGroup


def _tenant(request):
    return request.user.profile.tenant


def _next_position(tenant):
    return (Service.objects.filter(tenant=tenant).aggregate(top=Max('sort_order'))['top'] or 0) + 1


class ServiceListView(LoginRequiredMixin, TemplateView):
    template_name = 'authenticated/services/list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = _tenant(self.request)
        services = Service.objects.filter(tenant=tenant).select_related('group').order_by('sort_order', 'name')
        context['services'] = services
        context['groups'] = ServiceGroup.objects.filter(tenant=tenant)
        context['needs_prices'] = services.filter(price=0, active=True).exists()
        context['group_form'] = ServiceGroupForm(tenant=tenant)
        return context


class ServiceFormMixin:
    model = Service
    form_class = ServiceForm
    template_name = 'authenticated/services/form.html'
    success_url = reverse_lazy('frontend:service_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['tenant'] = _tenant(self.request)
        return kwargs


class ServiceCreateView(LoginRequiredMixin, WriteRequiresAccessMixin, ServiceFormMixin, CreateView):
    def form_valid(self, form):
        tenant = _tenant(self.request)
        form.instance.tenant = tenant
        form.instance.sort_order = _next_position(tenant)
        return super().form_valid(form)


class ServiceUpdateView(LoginRequiredMixin, WriteRequiresAccessMixin, ServiceFormMixin, UpdateView):
    # Editing changes future bookings only: booking lines keep their own copy of name, group and price.
    def get_queryset(self):
        return Service.objects.filter(tenant=_tenant(self.request))


class ServiceQuickCreateView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request):
        tenant = _tenant(request)
        data = request.POST.copy()
        data['active'] = 'on'
        form = ServiceForm(data, tenant=tenant)
        if not form.is_valid():
            return JsonResponse({'errors': form.errors.get_json_data()}, status=400)
        service = form.save(commit=False)
        service.tenant = tenant
        service.sort_order = _next_position(tenant)
        service.save()
        return JsonResponse(service_option(service))


class ServiceActionMixin(LoginRequiredMixin, WriteRequiresAccessMixin):
    def get_service(self, pk):
        return get_object_or_404(Service, tenant=_tenant(self.request), pk=pk)


class ServiceToggleView(ServiceActionMixin, View):
    def post(self, request, pk):
        service = self.get_service(pk)
        service.active = not service.active
        service.save(update_fields=['active'])
        return redirect('frontend:service_list')


class ServiceDuplicateView(ServiceActionMixin, View):
    def post(self, request, pk):
        original = self.get_service(pk)
        Service.objects.create(
            tenant=original.tenant, name=f'{original.name} (copy)', group=original.group,
            price=original.price, deposit=original.deposit, duration_minutes=original.duration_minutes,
            colour=original.colour, active=original.active, sort_order=_next_position(original.tenant))
        return redirect('frontend:service_list')


class ServiceMoveView(ServiceActionMixin, View):
    def post(self, request, pk, direction):
        service = self.get_service(pk)
        ordered = list(Service.objects.filter(tenant=service.tenant).order_by('sort_order', 'name'))
        for position, item in enumerate(ordered):
            Service.objects.filter(pk=item.pk).update(sort_order=position)
        index = ordered.index(service)
        target = index - 1 if direction == 'up' else index + 1
        if 0 <= target < len(ordered):
            a, b = ordered[index], ordered[target]
            Service.objects.filter(pk=a.pk).update(sort_order=target)
            Service.objects.filter(pk=b.pk).update(sort_order=index)
        return redirect('frontend:service_list')


class ServiceDeleteView(ServiceActionMixin, View):
    def post(self, request, pk):
        service = self.get_service(pk)
        if service.booking_lines.exists() or service.appointments.exists():
            messages.error(request, 'This service has been used on a booking, so it cannot be deleted. Hide it instead.')
        else:
            service.delete()
        return redirect('frontend:service_list')


class ServiceGroupView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    def post(self, request, pk=None):
        tenant = _tenant(request)
        instance = get_object_or_404(ServiceGroup, tenant=tenant, pk=pk) if pk else None
        form = ServiceGroupForm(request.POST, instance=instance, tenant=tenant)
        if form.is_valid():
            group = form.save(commit=False)
            group.tenant = tenant
            if instance is None:
                group.sort_order = (ServiceGroup.objects.filter(tenant=tenant).aggregate(
                    top=Max('sort_order'))['top'] or 0) + 1
            group.save()
        else:
            for error in form.errors.get('name', []) or form.non_field_errors():
                messages.error(request, error)
        return redirect('frontend:service_list')
