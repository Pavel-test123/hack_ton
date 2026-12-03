"""Статус выполнения требования."""

from enum import StrEnum


class RequirementStatus(StrEnum):
    """Результат проверки одного требования."""

    PASSED = "passed"
    FAILED = "failed"
    MANUAL = "manual"
    NOT_APPLICABLE = "not_applicable"
    UNKNOWN = "unknown"
