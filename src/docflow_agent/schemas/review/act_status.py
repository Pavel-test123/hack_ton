"""Статус нормативного акта в реестре."""

from enum import StrEnum


class ActStatus(StrEnum):
    """Действует, отменён или статус неизвестен."""

    ACTIVE = "active"
    REPEALED = "repealed"
    UNKNOWN = "unknown"
