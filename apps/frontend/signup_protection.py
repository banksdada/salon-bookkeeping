"""Invisible anti-bot checks for the public sign-up form."""

HONEYPOT_FIELD = 'website'

# Deliberately generic: must not reveal which check fired.
REJECTED_MESSAGE = "We couldn't process your sign-up. Please reload the page and try again."


def honeypot_triggered(value):
    return bool((value or '').strip())
