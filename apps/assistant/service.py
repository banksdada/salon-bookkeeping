"""One request from the user: minimise, classify, check. Returns a draft or a question."""
from dataclasses import dataclass

from apps.assistant.drafts import validate_draft
from apps.assistant.minimise import minimise


@dataclass
class AssistantResponse:
    ok: bool
    draft: dict = None
    question: str = ''


def handle_sentence(sentence, client_names, categories, today, model):
    minimised = minimise(sentence, client_names, categories)
    raw = dict(model.parse(minimised.text, categories, today))
    # Amount and date come from the server's own reading of the sentence, never from the model.
    raw['amount'] = minimised.amount
    raw['date'] = minimised.date
    raw['description'] = ''
    checked = validate_draft(raw, categories, today)
    if not checked.ok:
        return AssistantResponse(ok=False, question=checked.question)
    return AssistantResponse(ok=True, draft=dict(checked.draft))
