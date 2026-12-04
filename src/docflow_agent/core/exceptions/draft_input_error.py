"""Недопустимые формулировки во входных данных."""

from .draft_error import DraftError


class DraftInputError(DraftError):
    code = "draft_input_error"
    http_status = 422
    message = "Недопустимые формулировки в запросе"
