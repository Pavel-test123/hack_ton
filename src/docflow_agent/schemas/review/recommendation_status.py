"""Статус рекомендации."""

from enum import StrEnum


class RecommendationStatus(StrEnum):
    """Что пользователь сделал с рекомендацией."""

    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    APPLIED = "applied"
    REJECTED = "rejected"
