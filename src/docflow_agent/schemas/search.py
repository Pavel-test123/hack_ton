"""Схемы поиска."""

from pydantic import BaseModel, Field

from .document import DocumentRead


class SearchResponse(BaseModel):
    query: str
    total: int
    items: list[DocumentRead] = Field(default_factory=list)
