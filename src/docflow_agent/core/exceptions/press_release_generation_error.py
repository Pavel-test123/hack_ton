"""Не удалось подготовить корректный пресс-релиз."""

from .draft_error import DraftError


class PressReleaseGenerationError(DraftError):
    code = "press_release_generation_error"
    http_status = 502
    message = "Не удалось подготовить пресс-релиз"
