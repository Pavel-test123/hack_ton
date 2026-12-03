"""Ошибка отсутствия проверки."""

from .base import AppError


class ReviewNotFound(AppError):
    code = "review_not_found"
    http_status = 404
    message = "Проверка не найдена"
