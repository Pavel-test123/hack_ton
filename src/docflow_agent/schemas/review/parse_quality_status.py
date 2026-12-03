"""Итог качества извлечения текста из PDF."""

from enum import StrEnum


class ParseQualityStatus(StrEnum):
    """Можно ли доверять извлечённому тексту."""

    OK = "ok"
    PARTIAL = "partial"
    FAILED = "failed"
