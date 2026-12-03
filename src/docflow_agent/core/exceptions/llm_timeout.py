"""Таймаут LLM-слоя."""

from .llm_error import LLMError


class LLMTimeout(LLMError):
    code = "llm_timeout"
    http_status = 504
    message = "Языковая модель не ответила вовремя"
