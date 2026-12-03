"""Подоценки проверки документа."""

from pydantic import BaseModel, Field


class ReviewScore(BaseModel):
    """Оценки по категориям; overall не скрывает критическую находку."""

    overall: int = Field(default=0, ge=0, le=100)
    structure: int | None = Field(default=None, ge=0, le=100)
    completeness: int | None = Field(default=None, ge=0, le=100)
    language: int | None = Field(default=None, ge=0, le=100)
    consistency: int | None = Field(default=None, ge=0, le=100)
    external_compliance: int | None = Field(default=None, ge=0, le=100)
