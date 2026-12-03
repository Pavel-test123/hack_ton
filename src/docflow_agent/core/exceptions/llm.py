"""Ошибки LLM-слоя (реэкспорт)."""

from .llm_error import LLMError
from .llm_timeout import LLMTimeout

__all__ = ["LLMError", "LLMTimeout"]
