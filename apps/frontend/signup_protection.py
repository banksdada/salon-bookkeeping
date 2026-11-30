"""Invisible anti-bot checks for the public sign-up form."""
import time

from django.conf import settings
from django.core import signing

TOKEN_FIELD = 'form_token'
TOKEN_SALT = 'frontend.signup.rendered-at'
# A rendered form stops being accepted after this long (reload to get a new one).
TOKEN_MAX_AGE_SECONDS = 24 * 60 * 60

HONEYPOT_FIELD = 'website'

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
