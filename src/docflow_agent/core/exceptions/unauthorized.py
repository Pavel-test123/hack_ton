"""Требуется авторизация."""

from .base import AppError


class Unauthorized(AppError):
    code = "unauthorized"
    http_status = 401
    message = "Требуется авторизация"
