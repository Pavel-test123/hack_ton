"""Вердикт по паре утверждений."""

from enum import StrEnum


class ContradictionVerdictStatus(StrEnum):
    """Противоречие подтверждено, опровергнуто или не определено."""

    CONTRADICTION = "contradiction"
    NO_CONTRADICTION = "no_contradiction"
    UNKNOWN = "unknown"
