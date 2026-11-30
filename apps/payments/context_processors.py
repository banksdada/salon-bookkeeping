from apps.payments.access import request_has_full_access


def access_status(request):
    """Expose has_full_access to templates so read-only accounts see a banner."""
    if not request.user.is_authenticated:
        return {}
    return {'has_full_access': request_has_full_access(request)}
