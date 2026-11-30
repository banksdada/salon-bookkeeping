"""Check the model's draft before it reaches a form. Model output is untrusted."""
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

ALLOWED_TYPES = {'income', 'expense', 'deposit', 'refund', 'payment'}


@dataclass
class DraftResult:
    ok: bool
    draft: dict = field(default_factory=dict)
    question: str = ''


def _ask(message):
    return DraftResult(ok=False, question=message)


def validate_draft(raw, categories, today):
    kind = str(raw.get('type', '')).strip().lower()
    if kind not in ALLOWED_TYPES:
        return _ask('Is this money in (income), money out (expense), a deposit, a refund or a payment?')

    try:
        amount = Decimal(str(raw.get('amount', '')).strip())
    except (InvalidOperation, ValueError):
        return _ask('How much was it? Please give an amount in pounds.')
    if amount <= 0 or amount.as_tuple().exponent < -2:
        return _ask('The amount needs to be more than zero, with at most two pence.')

    category = str(raw.get('category', '')).strip()
    if category not in categories:
        return _ask('Which category should this go under? Pick one from your list.')

    entry_date = today
    if raw.get('date'):
        try:
            entry_date = datetime.strptime(str(raw['date']), '%Y-%m-%d').date()
        except ValueError:
            return _ask('What date was it? Please give a date.')
        if entry_date > today:
            return _ask('That date is in the future. Did you mean a past date?')

    description = str(raw.get('description', '')).strip()[:255]
    return DraftResult(ok=True, draft={
        'type': kind, 'amount': f'{amount:.2f}', 'category': category,
        'date': entry_date, 'description': description,
    })
