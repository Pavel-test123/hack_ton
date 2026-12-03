"""Серьёзность находки."""

from enum import StrEnum


class FindingSeverity(StrEnum):
    """Насколько находка мешает использовать документ."""

    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    INFO = "info"
