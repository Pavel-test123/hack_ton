"""Категории находок при проверке акта."""

from enum import StrEnum


class ReviewCategory(StrEnum):
    """Смысловая группа, к которой относится находка."""

    PARSE_QUALITY = "parse_quality"
    TYPE = "type"
    STRUCTURE = "structure"
    COMPLETENESS = "completeness"
    LEXICAL = "lexical"
    INTERNAL_CONTRADICTION = "internal_contradiction"
    EXTERNAL_CONFLICT = "external_conflict"
    REFERENCE = "reference"
    LEGAL_RISK = "legal_risk"
    OTHER = "other"
