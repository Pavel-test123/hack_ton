"""Режим проверки, допустимый при текущем качестве парсинга."""

from enum import StrEnum


class ParseQualityMode(StrEnum):
    """Полная проверка, ограниченная проверка или блокировка."""

    FULL = "full"
    LIMITED = "limited"
    BLOCKED = "blocked"
