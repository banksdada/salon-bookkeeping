"""Models that turn one redacted sentence into a draft dict.

StandInModel is rule-based and needs no network. It lets the whole flow be
tested before a live provider is chosen. A live provider must implement the
same parse() method and is only switched on after a data processing agreement.
"""
import json
import re
import urllib.request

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


def _post_json(url, headers, body, timeout):
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method='POST')
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode())


class MiniMaxModel:
    """Sends the minimised sentence and the salon's category names; reads back a type and category."""

    INSTRUCTIONS = (
        'You classify one bookkeeping sentence for a UK beauty salon. '
        'Reply with JSON only: {"type": "income" | "expense" | "deposit" | "refund" | "payment", '
        '"category": one of the listed categories or ""}. Placeholders such as [AMOUNT] stand for hidden values.'
    )

    def __init__(self, api_key, base_url, model_name, post=None):
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        self.model_name = model_name
        self.post = post or _post_json

    def parse(self, sentence, categories, today):
        body = {
            'model': self.model_name,
            'max_tokens': 200,
            'system': self.INSTRUCTIONS,
            'messages': [{'role': 'user', 'content': f'Categories: {json.dumps(list(categories))}\nSentence: {sentence}'}],
        }
        headers = {'x-api-key': self.api_key, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'}
        try:
            reply = self.post(f'{self.base_url}/messages', headers, body, 15)
            text = ''.join(block.get('text', '') for block in reply.get('content', []) if block.get('type') == 'text')
            draft = json.loads(text)
        except (OSError, ValueError, AttributeError, TypeError):
            return {}
        if not isinstance(draft, dict):
            return {}
        return {'type': draft.get('type', ''), 'category': draft.get('category', '')}


def get_model():
    """Return the model the settings choose. A live provider is refused until its agreement is signed."""
    provider = getattr(settings, 'ASSISTANT_PROVIDER', 'standin')
    if provider == 'standin':
        return StandInModel()
    # Test-only mode allows a live model for dummy sentences. It is never for customer data.
    if not (getattr(settings, 'ASSISTANT_DPA_SIGNED', False) or getattr(settings, 'ASSISTANT_TEST_ONLY', False)):
        raise ImproperlyConfigured('A live assistant provider needs a signed data processing agreement.')
    if provider == 'minimax':
        if not getattr(settings, 'ASSISTANT_MINIMAX_API_KEY', ''):
            raise ImproperlyConfigured('ASSISTANT_MINIMAX_API_KEY is not set.')
        return MiniMaxModel(
            api_key=settings.ASSISTANT_MINIMAX_API_KEY,
            base_url=settings.ASSISTANT_MINIMAX_BASE_URL,
            model_name=settings.ASSISTANT_MINIMAX_MODEL,
        )
    raise ImproperlyConfigured(f"Assistant provider '{provider}' is not built yet.")
