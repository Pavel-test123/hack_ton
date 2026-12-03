"""Хранилище готовых отчётов проверки."""

from uuid import UUID

from ...schemas.review.review_report import ReviewReport


class ReviewStore:
    """Простое in-memory хранилище отчётов для MVP."""

    def __init__(self) -> None:
        self._items: dict[UUID, ReviewReport] = {}

    def save(self, report: ReviewReport) -> None:
        self._items[report.review_id] = report

    def get(self, review_id: UUID) -> ReviewReport | None:
        return self._items.get(review_id)
