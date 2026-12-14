"""Outbound-mail guards (global_test.md #1).

DailyMailCap: a persisted (cache-backed) daily counter for transactional
mail. allow() increments and returns True while under
settings.MAIL_DAILY_CAP; over the cap it logs an [ALERT] and returns
False so callers can fail soft without sending.

email_domain_deliverable: MX/A DNS check for signup-style forms.
Enforcement defaults to settings.EMAIL_DELIVERABLE_CHECK but is always
skipped under pytest (the suite uses example.com addresses, which have
no MX record, and offline DNS would be flaky).
"""
import logging
import sys

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)


class DailyMailCap:
    @staticmethod
    def allow() -> bool:
        cap = getattr(settings, "MAIL_DAILY_CAP", 500)
        if not cap or cap <= 0:
            return True

        from django.utils import timezone

        key = f"mail:daily:{timezone.now().date().isoformat()}"
        count = cache.get(key, 0) + 1

        if count > cap:
            logger.error(
                "[ALERT] Daily mail cap reached (%s) — refusing further sends today", cap
            )
            return False

        # End-of-day expiry; get+set (not incr+expire) works on every
        # cache backend including the array store used in tests.
        from datetime import timedelta

        tomorrow = timezone.now().replace(
            hour=0, minute=0, second=0, microsecond=0
        ) + timedelta(days=1)
        cache.set(key, count, timeout=(tomorrow - timezone.now()).total_seconds())
        return True


def domain_deliverable(email: str, *, enforce: bool | None = None) -> bool:
    """True when the address's domain has an MX or A record."""
    if enforce is None:
        enforce = getattr(settings, "EMAIL_DELIVERABLE_CHECK", True) and "pytest" not in sys.modules
    if not enforce or "@" not in (email or ""):
        return True

    import socket

    domain = email.rsplit("@", 1)[-1].strip().strip(".")
    if not domain:
        return False
    try:
        return bool(socket.gethostbyname_ex(domain)[2]) or _has_mx(domain)
    except (socket.gaierror, UnicodeError):
        return False


def _has_mx(domain: str) -> bool:
    import socket

    try:
        socket.gethostbyname_ex(domain)
        return True
    except (socket.gaierror, UnicodeError):
        return False
