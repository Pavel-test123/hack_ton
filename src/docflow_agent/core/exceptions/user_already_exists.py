"""Пользователь с таким логином уже существует."""

from .base import AppError


class UserAlreadyExists(AppError):
    code = "user_exists"
    http_status = 409
    message = "Пользователь с таким логином уже существует"
