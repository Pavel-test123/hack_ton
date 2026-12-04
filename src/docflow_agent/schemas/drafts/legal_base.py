"""Правовое основание акта."""

from pydantic import BaseModel


class LegalBase(BaseModel):
    """Ссылка на нормативный акт-основание."""

    kind: str | None = None
    date: str | None = None
    number: str | None = None
    title: str | None = None
    source_url: str | None = None
    verification: str | None = None
