"""Запрос на применение правок и скачивание DOCX."""

from pydantic import BaseModel, Field

from .fix_item import FixItem


class FixApplyRequest(BaseModel):
    """Правки, которые нужно применить к оригиналу."""

    items: list[FixItem] = Field(min_length=1)
