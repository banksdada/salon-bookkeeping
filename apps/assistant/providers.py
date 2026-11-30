"""Models that turn one redacted sentence into a draft dict.

StandInModel is rule-based and needs no network. It lets the whole flow be
tested before a live provider is chosen. A live provider must implement the
same parse() method and is only switched on after a data processing agreement.
"""
import re

EXPENSE_WORDS = {'bought', 'spent', 'paid', 'bill', 'invoice', 'stock', 'rent', 'fee', 'fees'}


class StandInModel:
    def parse(self, sentence, categories, today):
        words = set(re.findall(r"[a-z']+", sentence.lower()))
        amount_match = re.search(r'£\s?(\d+(?:\.\d{1,2})?)', sentence)
        kind = 'expense' if words & EXPENSE_WORDS else 'income'
        category = next((c for c in categories if c.lower() in sentence.lower()), '')
        return {
            'type': kind,
            'amount': amount_match.group(1) if amount_match else '',
            'category': category,
            'description': '',
        }
