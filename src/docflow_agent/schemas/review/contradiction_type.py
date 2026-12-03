"""Тип внутреннего противоречия."""

from enum import StrEnum


class ContradictionType(StrEnum):
    """Категория конфликта между двумя утверждениями."""

    DEADLINE_CONFLICT = "deadline_conflict"
    PERIODICITY_CONFLICT = "periodicity_conflict"
    VALUE_CONFLICT = "value_conflict"
    DATE_CONFLICT = "date_conflict"
    MODALITY_CONFLICT = "modality_conflict"
    DEFINITION_CONFLICT = "definition_conflict"
