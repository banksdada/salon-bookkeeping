"""One request from the user: redact, parse, check. Returns a draft or a question."""
from dataclasses import dataclass

from apps.assistant.drafts import validate_draft
from apps.assistant.redact import Redaction


@dataclass
class AssistantResponse:
    ok: bool
    draft: dict = None
    question: str = ''


def handle_sentence(sentence, client_names, categories, today, model):
    redaction = Redaction(client_names)
    safe_sentence = redaction.redact(sentence)
    raw = model.parse(safe_sentence, categories, today)
    checked = validate_draft(raw, categories, today)
    if not checked.ok:
        return AssistantResponse(ok=False, question=checked.question)
    draft = dict(checked.draft)
    draft['description'] = redaction.restore(draft['description'])
    return AssistantResponse(ok=True, draft=draft)
