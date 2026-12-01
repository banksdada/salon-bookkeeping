from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.views import View

from apps.frontend.business_forms import BusinessProfileForm
from apps.payments.access import WriteRequiresAccessMixin
from apps.salon.models import BusinessProfile


class BusinessProfileView(LoginRequiredMixin, WriteRequiresAccessMixin, View):
    template_name = 'authenticated/business/profile.html'

    def _instance(self, request):
        tenant = request.user.profile.tenant
        profile, _ = BusinessProfile.objects.get_or_create(
            tenant=tenant, defaults={'business_name': tenant.name})
        return profile

    def get(self, request):
        form = BusinessProfileForm(instance=self._instance(request))
        return render(request, self.template_name, {'form': form})

    def post(self, request):
        profile = self._instance(request)
        form = BusinessProfileForm(request.POST, instance=profile)
        if not form.is_valid():
            return render(request, self.template_name, {'form': form})
        form.save()
        messages.success(request, 'Your business details are saved. New invoices will use them.')
        return redirect('frontend:business_profile')
