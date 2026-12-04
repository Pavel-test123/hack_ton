"""Неверный логин или пароль."""

from .base import AppError


class InvalidCredentials(AppError):
    code = "invalid_credentials"
    http_status = 401
    message = "Неверный логин или пароль"
