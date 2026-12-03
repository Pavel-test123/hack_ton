"""Batch ссылок для LLM."""

from pydantic import BaseModel, Field

from .reference_batch_item import ReferenceBatchItem


class ReferenceBatch(BaseModel):
    """Список актов, который отправляется в LLM одним запросом."""

    acts: list[ReferenceBatchItem] = Field(default_factory=list)
