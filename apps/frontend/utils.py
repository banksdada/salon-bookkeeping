from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from apps.tenants.models import Tenant


class TenantMixin(LoginRequiredMixin):
    """Ensures view only shows data for the user's tenant."""

    def get_queryset(self):
        qs = super().get_queryset()
        tenant = self.request.user.profile.tenant
        return qs.filter(tenant=tenant)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['tenant'] = self.request.user.profile.tenant
        return context
