"""Регистрация новых пользователей отключена."""

from .base import AppError


class RegistrationDisabled(AppError):
    code = "registration_disabled"
    http_status = 403
    message = "Регистрация отключена"
