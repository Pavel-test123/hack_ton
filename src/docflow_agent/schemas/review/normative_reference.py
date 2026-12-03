"""Ссылка на внешний нормативный акт."""

from datetime import date as date_type

from pydantic import BaseModel, Field


class NormativeReference(BaseModel):
    """Извлечённые реквизиты ссылки на другой акт."""

    id: str = Field(min_length=1)
    act_type: str
    number: str | None = None
    date: date_type | None = None
    date_text: str | None = None
    title: str | None = None
    issuer: str | None = None
    unit_id: str | None = None
    path: str | None = None
    page_from: int = Field(default=1, ge=1)
    page_to: int | None = Field(default=None, ge=1)
    quote: str = Field(min_length=1)
