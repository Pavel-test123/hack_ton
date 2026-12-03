"""Статус определения типа акта."""

from enum import StrEnum


class TypeDetectionStatus(StrEnum):
    """Насколько уверенно удалось определить профиль акта."""

    DETECTED = "detected"
    AMBIGUOUS = "ambiguous"
    UNKNOWN = "unknown"
