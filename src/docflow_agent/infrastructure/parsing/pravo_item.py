"""Элемент списка документов pravo.gov.ru."""

from typing import Any

from pydantic import BaseModel, Field


class PravoListItem(BaseModel):
    eo_number: str
    block: str
    raw: dict[str, Any] = Field(default_factory=dict)
