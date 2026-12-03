"""Типы генерируемых правовых актов."""

from enum import StrEnum


class DraftType(StrEnum):
    """Четыре поддерживаемых профиля актов."""

    GOVERNMENT_RESOLUTION = "government_resolution"
    GOVERNMENT_ORDER = "government_order"
    GOVERNOR_DECREE = "governor_decree"
    GOVERNOR_ORDER = "governor_order"
