"""Models that turn one redacted sentence into a draft dict.

StandInModel is rule-based and needs no network. It lets the whole flow be
tested before a live provider is chosen. A live provider must implement the
same parse() method and is only switched on after a data processing agreement.
"""
import re

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

EXPENSE_WORDS = {'bought', 'spent', 'paid', 'bill', 'invoice', 'stock', 'rent', 'fee', 'fees'}


def _normal(text):
    """Lowercase words only, so 'Chair & Room Rent' matches 'chair room rent'."""
    return ' ' + ' '.join(re.findall(r'[a-z0-9]+', text.lower())) + ' '


class StandInModel:
    def parse(self, sentence, categories, today):
        words = set(re.findall(r"[a-z']+", sentence.lower()))
        kind = 'expense' if words & EXPENSE_WORDS else 'income'
        category = next((c for c in categories if _normal(c) in _normal(sentence)), '')
        return {'type': kind, 'category': category}


def get_model():
    """Return the model the settings choose. A live provider is refused until its agreement is signed."""
    provider = getattr(settings, 'ASSISTANT_PROVIDER', 'standin')
    if provider == 'standin':
        return StandInModel()
    if not getattr(settings, 'ASSISTANT_DPA_SIGNED', False):
        raise ImproperlyConfigured('A live assistant provider needs a signed data processing agreement.')
    raise ImproperlyConfigured(f"Assistant provider '{provider}' is not built yet.")
