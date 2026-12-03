"""Ошибка LLM-слоя."""

from .base import AppError


class LLMError(AppError):
    code = "llm_error"
    http_status = 502
    message = "Ошибка при обращении к языковой модели"
