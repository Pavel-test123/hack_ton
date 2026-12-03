"""Не удалось собрать PDF проекта."""

from .draft_error import DraftError


class DraftRenderError(DraftError):
    code = "draft_render_error"
    http_status = 500
    message = "Не удалось собрать PDF проекта акта"
