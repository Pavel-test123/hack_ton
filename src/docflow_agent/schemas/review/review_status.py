"""Итоговый статус проверки документа."""

from enum import StrEnum


class ReviewStatus(StrEnum):
    """Гейт, а не средняя оценка: критическая находка блокирует документ."""

    BLOCKED = "blocked"
    NEEDS_WORK = "needs_work"
    READY_FOR_REVIEW = "ready_for_review"
