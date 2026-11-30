"""Invisible anti-bot checks for the public sign-up form."""
import hashlib
import time

from django.conf import settings
from django.core import signing
from django.core.cache import cache

TOKEN_FIELD = 'form_token'
TOKEN_SALT = 'frontend.signup.rendered-at'
# A rendered form stops being accepted after this long (reload to get a new one).
TOKEN_MAX_AGE_SECONDS = 24 * 60 * 60

HONEYPOT_FIELD = 'website'

RATE_LIMIT_WINDOW_SECONDS = 60 * 60
RATE_LIMITED_MESSAGE = 'Too many attempts. Please try again later.'

# Deliberately generic: must not reveal which check fired.
REJECTED_MESSAGE = "We couldn't process your sign-up. Please reload the page and try again."


def honeypot_triggered(value):
    return bool((value or '').strip())


def make_token():
    """Signed record of when the form was rendered."""
    return signing.dumps({'t': time.time()}, salt=TOKEN_SALT)


def token_is_acceptable(token):
    """True if the token is genuine, not stale, and old enough to be human."""
    if not token:
        return False
    try:
        data = signing.loads(token, salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE_SECONDS)
        rendered_at = float(data['t'])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return False
    min_seconds = getattr(settings, 'SIGNUP_MIN_SECONDS', 3)
    return time.time() - rendered_at >= min_seconds


def _count_attempt(kind, identifier):
    """Increment and return this hour's attempt count (fixed window from first hit)."""
    digest = hashlib.sha256(identifier.encode()).hexdigest()
    key = f'signup-attempts:{kind}:{digest}'
    cache.add(key, 0, RATE_LIMIT_WINDOW_SECONDS)
    try:
        return cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, RATE_LIMIT_WINDOW_SECONDS)
        return 1


def register_attempt_and_check_limit(request):
    """Count this sign-up submission (valid or not); True if it is over a limit.

    Uses REMOTE_ADDR only: X-Forwarded-For is client-controlled and not trusted.
    """
    ip = request.META.get('REMOTE_ADDR', '')
    email = (request.POST.get('email') or '').strip().lower()
    ip_count = _count_attempt('ip', ip)
    email_count = _count_attempt('email', email) if email else 0
    return (
        ip_count > getattr(settings, 'SIGNUP_RATE_LIMIT_IP', 5)
        or email_count > getattr(settings, 'SIGNUP_RATE_LIMIT_EMAIL', 3)
    )
