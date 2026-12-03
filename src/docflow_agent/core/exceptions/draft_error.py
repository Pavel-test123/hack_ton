"""Базовая ошибка генерации проекта акта."""

from .base import AppError


class DraftError(AppError):
    code = "draft_error"
    http_status = 400
    message = "Ошибка генерации проекта акта"
