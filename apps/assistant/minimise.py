"""Strip a sentence down to what the model needs before it leaves the server.

The model gets placeholders and vocabulary words only. Amounts and dates are
kept here, on the server, and the model never sees them. Words outside the
vocabulary are dropped, so a free-text note such as a health detail never
reaches the model.
"""
import re
from dataclasses import dataclass

from apps.assistant.redact import Redaction

AMOUNT_RE = re.compile(r'£\s?(\d+(?:\.\d{1,2})?)')
DATE_RE = re.compile(r'\b(\d{4}-\d{2}-\d{2})\b')
TOKEN_RE = re.compile(r'\[(?:AMOUNT|DATE|client \d+)\]|[A-Za-z0-9]+')

TYPE_WORDS = {
    'income', 'expense', 'deposit', 'refund', 'payment', 'took', 'paid', 'spent', 'bought',
    'bill', 'invoice', 'stock', 'rent', 'fee', 'fees', 'cash', 'card', 'got', 'received',
    'sent', 'back', 'returned', 'transfer', 'bank',
}
CONNECTORS = {'for', 'from', 'on', 'the', 'a', 'an', 'of', 'and', 'with', 'to', 'at', 'in', 'by'}


@dataclass
class Minimised:
    text: str
    amount: str
    date: str


def _vocabulary(categories):
    words = set(TYPE_WORDS) | CONNECTORS
    for name in categories:
        words.update(re.findall(r'[a-z0-9]+', name.lower()))
    return words


def minimise(sentence, client_names, categories):
    text = Redaction(client_names).redact(sentence)

    amount = ''
    amount_match = AMOUNT_RE.search(text)
    if amount_match:
        amount = amount_match.group(1)
        text = AMOUNT_RE.sub('[AMOUNT]', text, count=1)

    entry_date = ''
    date_match = DATE_RE.search(text)
    if date_match:
        entry_date = date_match.group(1)
        text = DATE_RE.sub('[DATE]', text, count=1)

    vocabulary = _vocabulary(categories)
    kept = []
    for token in TOKEN_RE.findall(text):
        if token.startswith('['):
            kept.append(token)
        elif token.lower() in vocabulary:
            kept.append(token.lower())
    return Minimised(text=' '.join(kept), amount=amount, date=entry_date)
