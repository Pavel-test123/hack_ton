"""Постраничный список сохранённых проверок."""

from pydantic import BaseModel, Field

from .review_list_item import ReviewListItem


class ReviewList(BaseModel):
    """История проверок с общим количеством и страницей."""

    items: list[ReviewListItem] = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
    retention_days: int = 0
