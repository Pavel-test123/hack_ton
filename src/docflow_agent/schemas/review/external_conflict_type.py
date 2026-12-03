"""Тип конфликта с внешней нормой."""

from enum import StrEnum


class ExternalConflictType(StrEnum):
    """Категория возможного конфликта с законодательством."""

    HIGHER_NORM_CONFLICT = "higher_norm_conflict"
    COMPETENCE_CONFLICT = "competence_conflict"
    TERM_CONFLICT = "term_conflict"
    DUPLICATE_CONFLICT = "duplicate_conflict"
    CITATION_CONFLICT = "citation_conflict"
    TEMPORAL_CONFLICT = "temporal_conflict"
    VALUE_CONFLICT = "value_conflict"
    OTHER = "other"
