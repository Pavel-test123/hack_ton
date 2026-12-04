"""Очистка пользовательского запроса от заглушек до передачи в LLM."""

from ...schemas.drafts.draft_create_request import DraftCreateRequest
from .placeholder_detector import PlaceholderDetector

_OPTIONAL_TEXT_FIELDS = (
    "title",
    "deadline",
    "executor_name",
    "executor_phone",
    "executor_department",
    "signer_position",
    "signer_name",
    "legal_bases",
    "attachments_note",
    "extra_requirements",
    "example_text",
)


class DraftRequestSanitizer:
    """Убирает из запроса значения, которые не несут смысла."""

    def __init__(
        self,
        placeholder_detector: PlaceholderDetector | None = None,
    ) -> None:
        self._placeholders = placeholder_detector or PlaceholderDetector()

    def sanitize(self, request: DraftCreateRequest) -> DraftCreateRequest:
        updates: dict[str, None] = {}
        for field in _OPTIONAL_TEXT_FIELDS:
            value = getattr(request, field)
            if value is not None and self._placeholders.is_placeholder(value):
                updates[field] = None
        return request.model_copy(update=updates) if updates else request

    def sanitize_answers(
        self,
        answers: dict[str, str] | None,
    ) -> dict[str, str] | None:
        if not answers:
            return answers
        cleaned = {
            key: value
            for key, value in answers.items()
            if not self._placeholders.is_placeholder(value)
        }
        return cleaned or None
