"""Список проектов актов."""

from pydantic import BaseModel, Field

from .draft_read import DraftRead


class DraftList(BaseModel):
    """Постраничный список черновиков."""

    items: list[DraftRead] = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
