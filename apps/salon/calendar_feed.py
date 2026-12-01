"""Reads a salon's calendar feed (iCal / .ics) and encrypts the feed link it is given."""
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from cryptography.fernet import Fernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from icalendar import Calendar

LONDON = ZoneInfo('Europe/London')
MAX_BYTES = 1024 * 1024
TIMEOUT_SECONDS = 10


def _fernet():
    key = getattr(settings, 'CALENDAR_ENCRYPTION_KEY', '')
    if not key:
        raise ImproperlyConfigured('CALENDAR_ENCRYPTION_KEY is not set, so calendar links cannot be stored.')
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt_link(url):
    return _fernet().encrypt(url.encode()).decode()


def decrypt_link(token):
    return _fernet().decrypt(token.encode()).decode()


def fetch_ics(url):
    """Download a feed over https only, with a timeout and a size limit."""
    if not url.startswith('https://'):
        raise ValueError('Calendar links must start with https://')
    response = requests.get(url, timeout=TIMEOUT_SECONDS, stream=True)
    response.raise_for_status()
    body = b''
    for chunk in response.iter_content(chunk_size=65536):
        body += chunk
        if len(body) > MAX_BYTES:
            raise ValueError('The calendar feed is too large.')
    return body


def _to_london_naive(value):
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(LONDON).replace(tzinfo=None)
        return value
    return None  # a date with no time: not an appointment


def parse_events(ics_bytes):
    """Return timed events as dicts. All-day entries and recurring rules are skipped for now."""
    calendar = Calendar.from_ical(ics_bytes)
    events = []
    for component in calendar.walk('VEVENT'):
        if component.get('RRULE'):
            continue
        starts_at = _to_london_naive(component.decoded('DTSTART'))
        ends_value = component.decoded('DTEND', None)
        ends_at = _to_london_naive(ends_value)
        if starts_at is None or ends_at is None:
            continue
        events.append({'uid': str(component.get('UID')), 'starts_at': starts_at, 'ends_at': ends_at})
    return events
