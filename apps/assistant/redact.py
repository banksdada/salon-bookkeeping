"""Replace client names with placeholders before text leaves the server.

The mapping stays in memory on the server. Restore puts names back into
replies shown to the user.
"""
import re


class Redaction:
    def __init__(self, client_names):
        # Longest names first so "Mia Patel" wins over "Mia".
        self.names = sorted({n.strip() for n in client_names if n and n.strip()},
                            key=len, reverse=True)
        self.placeholders = {}  # placeholder -> original name

    def _placeholder_for(self, name):
        for placeholder, original in self.placeholders.items():
            if original.lower() == name.lower():
                return placeholder
        placeholder = f'[client {len(self.placeholders) + 1}]'
        self.placeholders[placeholder] = name
        return placeholder

    def redact(self, text):
        for name in self.names:
            pattern = re.compile(re.escape(name), re.IGNORECASE)
            text = pattern.sub(lambda m: self._placeholder_for(name), text)
        return text

    def restore(self, text):
        for placeholder, original in self.placeholders.items():
            text = text.replace(placeholder, original)
        return text
