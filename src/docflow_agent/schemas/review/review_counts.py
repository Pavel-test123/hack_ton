"""Количество находок по серьёзности."""

from pydantic import BaseModel, Field


class ReviewCounts(BaseModel):
    """Сводка для шапки отчёта и фильтров на фронте."""

    critical: int = Field(default=0, ge=0)
    major: int = Field(default=0, ge=0)
    minor: int = Field(default=0, ge=0)
    info: int = Field(default=0, ge=0)
    total: int = Field(default=0, ge=0)
