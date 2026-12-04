"""Раздел структурированной сводки проверяемого документа."""

from pydantic import BaseModel, Field


class ReviewSummarySection(BaseModel):
    """Один раздел сводки по шаблону модуля парсера."""

    key: str = Field(min_length=1)
    title: str = Field(min_length=1)
    text: str = ""
