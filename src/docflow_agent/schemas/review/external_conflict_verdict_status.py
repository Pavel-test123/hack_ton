"""Статус вердикта по внешней норме."""

from enum import StrEnum


class ExternalConflictVerdictStatus(StrEnum):
    """Конфликт подтверждён, отсутствует или не определён."""

    CONFLICT = "conflict"
    NO_CONFLICT = "no_conflict"
    UNKNOWN = "unknown"
