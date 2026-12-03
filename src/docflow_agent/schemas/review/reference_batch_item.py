"""Акт в batch-запросе к LLM."""

from pydantic import BaseModel, Field


class ReferenceBatchItem(BaseModel):
    """Реквизиты акта и результат внешнего lookup."""

    id: str = Field(min_length=1)
    act_type: str
    number: str | None = None
    date: str | None = None
    date_text: str | None = None
    title: str | None = None
    lookup_source: str = "publication.pravo.gov.ru"
    found: bool = False
    official_url: str
    lookup_notes: str | None = None
