"""Batch ответа LLM по правкам."""

from pydantic import BaseModel, Field

from .fix_item import FixItem


class FixPlanBatch(BaseModel):
    """Контейнер предложенных правок."""

    summary: str = ""
    items: list[FixItem] = Field(default_factory=list)
