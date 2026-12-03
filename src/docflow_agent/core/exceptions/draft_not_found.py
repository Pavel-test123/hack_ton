"""Проект акта не найден."""

from .draft_error import DraftError


class DraftNotFound(DraftError):
    code = "draft_not_found"
    http_status = 404
    message = "Проект акта не найден"
