"""Доступ запрещён."""

from .base import AppError


class AccessDenied(AppError):
    code = "access_denied"
    http_status = 403
    message = "Доступ запрещён"
