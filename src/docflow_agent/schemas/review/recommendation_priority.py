"""Приоритет рекомендации."""

from enum import StrEnum


class RecommendationPriority(StrEnum):
    """Насколько срочно нужно реагировать на рекомендацию."""

    BLOCKING = "blocking"
    IMPORTANT = "important"
    MINOR = "minor"
    QUESTION = "question"
