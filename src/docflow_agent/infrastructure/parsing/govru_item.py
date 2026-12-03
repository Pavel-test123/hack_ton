"""Элемент RSS-ленты government.ru."""

from datetime import date
from typing import Any

from pydantic import BaseModel, Field


class GovRuItem(BaseModel):
    guid: str
    title: str
    link: str
    published_at: date | None = None
    description: str = ""
    raw: dict[str, Any] = Field(default_factory=dict)
