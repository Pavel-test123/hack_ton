"""Запись каталога проверенных правовых оснований."""

from pydantic import BaseModel, Field


class LegalBasisCatalogEntry(BaseModel):
    """Акт, который можно предлагать как правовое основание."""

    act_type: str
    number: str
    date: str
    title: str
    issuer: str | None = None
    region: str | None = None
    source_url: str | None = None
    keywords: list[str] = Field(default_factory=list)
