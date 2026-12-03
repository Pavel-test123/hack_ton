"""Статус обработки находки."""

from enum import StrEnum


class FindingStatus(StrEnum):
    """Что произошло с находкой после проверки."""

    OPEN = "open"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    FIXED = "fixed"
