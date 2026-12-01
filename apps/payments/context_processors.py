from apps.payments.access import request_has_full_access, trial_days_left
from apps.payments.models import TenantSubscription


def access_status(request):
    """Expose access and trial countdown to templates."""
    if not request.user.is_authenticated:
        return {}
    tenant = getattr(getattr(request.user, 'profile', None), 'tenant', None)
    subscription = TenantSubscription.objects.filter(tenant=tenant).first() if tenant else None
    return {
        'has_full_access': request_has_full_access(request),
        'trial_days_left': trial_days_left(tenant),
        'trial_ends_at': subscription.trial_ends_at if subscription else None,
    }
