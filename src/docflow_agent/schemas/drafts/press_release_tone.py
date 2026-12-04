"""Варианты тона пресс-релиза."""

from enum import StrEnum


class PressReleaseTone(StrEnum):
    """Полноформатный релиз или короткая версия для соцсетей."""

    OFFICIAL = "official"
    SOCIAL = "social"
