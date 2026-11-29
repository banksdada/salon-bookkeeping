from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.http import HttpResponseForbidden
from django.core.exceptions import ObjectDoesNotExist
from apps.tenants.models import Tenant


class TenantMixin(LoginRequiredMixin):
    """Ensures view only shows data for the user's tenant."""

    def get_queryset(self):
        qs = super().get_queryset()
        try:
            tenant = self.request.user.profile.tenant
            return qs.filter(tenant=tenant)
        except ObjectDoesNotExist:
            # User has no Profile - return empty queryset
            return qs.none()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        try:
            context['tenant'] = self.request.user.profile.tenant
        except ObjectDoesNotExist:
            # User has no Profile - deny access
            return None
        return context

    def dispatch(self, request, *args, **kwargs):
        """Check if user has a Profile before allowing access."""
        # Let LoginRequiredMixin handle authentication first
        if not request.user.is_authenticated:
            # Let parent handle unauthenticated user (will redirect to login)
            return super().dispatch(request, *args, **kwargs)

        # User is authenticated - verify they have a Profile before proceeding
        try:
            # Try to access profile - this will raise RelatedObjectDoesNotExist if missing
            request.user.profile.tenant
        except ObjectDoesNotExist:
            # User has no Profile - deny access with 403
            return HttpResponseForbidden("User profile not found. Access denied.")

        # Profile exists, proceed with normal dispatch
        return super().dispatch(request, *args, **kwargs)
