"""Не удалось сгенерировать корректный JSON проекта."""

from .draft_error import DraftError


class DraftGenerationError(DraftError):
    code = "draft_generation_error"
    http_status = 502
    message = "Не удалось сгенерировать проект акта"
