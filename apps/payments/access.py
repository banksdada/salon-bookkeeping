"""Subscription access rules.

Full access: no billing record (legacy accounts), a trial that hasn't expired,
an active subscription, or a past-due subscription during Stripe's retries.
Read-only: an expired trial, or a cancelled subscription.

Read-only accounts can still see the dashboard, recent records and the billing
page, so they can add a card and subscribe.
"""
from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist
from django.shortcuts import redirect
from django.utils import timezone
from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.payments.models import TenantSubscription

BILLING_URL = '/api/payments/methods/'
TRIAL_ENDED_MESSAGE = 'Your free trial has ended. Add a card and subscribe to keep making changes.'
RECENT_DAYS = 30


def tenant_for_user(user):
    try:
        return user.profile.tenant
    except ObjectDoesNotExist:
        return None


def has_full_access(tenant):
    if tenant is None:
        return False
    subscription = TenantSubscription.objects.filter(tenant=tenant).first()
    if subscription is None:
        return True
    if subscription.status in ('active', 'past_due'):
        return True
    if subscription.status == 'trialing':
        return subscription.trial_ends_at is None or subscription.trial_ends_at > timezone.now()
    return False


def request_has_full_access(request):
    if not request.user.is_authenticated:
        return False
    tenant = tenant_for_user(request.user)
    if tenant is None:
        # No profile means no billing record, so nothing to restrict.
        return True
    return has_full_access(tenant)


def recent_only(queryset, date_field='date', request=None):
    """Limit a queryset to the last RECENT_DAYS days for read-only accounts."""
    if request is not None and request_has_full_access(request):
        return queryset
    cutoff = timezone.now().date() - timedelta(days=RECENT_DAYS)
    return queryset.filter(**{f'{date_field}__gte': cutoff})


class WriteRequiresAccessMixin:
    """Views: block create/update/delete for read-only accounts."""

    def dispatch(self, request, *args, **kwargs):
        if (request.method not in SAFE_METHODS
                and request.user.is_authenticated
                and not request_has_full_access(request)):
            messages.error(request, TRIAL_ENDED_MESSAGE)
            return redirect(BILLING_URL)
        return super().dispatch(request, *args, **kwargs)


class FullAccessRequiredMixin:
    """Views: block the whole page for read-only accounts (reports, exports)."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request_has_full_access(request):
            messages.error(request, TRIAL_ENDED_MESSAGE)
            return redirect(BILLING_URL)
        return super().dispatch(request, *args, **kwargs)


class WriteRequiresAccess(BasePermission):
    """DRF: reads for everyone, writes only with full access."""
    message = TRIAL_ENDED_MESSAGE

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return request_has_full_access(request)


class FullAccessRequired(BasePermission):
    """DRF: the whole endpoint is for full-access accounts only."""
    message = TRIAL_ENDED_MESSAGE

    def has_permission(self, request, view):
        return request_has_full_access(request)


def trial_days_left(tenant):
    """Whole days left in the free trial (rounded up), or None if not on a trial."""
    if tenant is None:
        return None
    subscription = TenantSubscription.objects.filter(tenant=tenant).first()
    if subscription is None or subscription.status != 'trialing' or subscription.trial_ends_at is None:
        return None
    seconds_left = (subscription.trial_ends_at - timezone.now()).total_seconds()
    if seconds_left <= 0:
        return 0
    return int(-(-seconds_left // 86400))
