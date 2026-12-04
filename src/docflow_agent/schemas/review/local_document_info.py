"""Документ, найденный в локальной базе при проверке."""

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field


class LocalDocumentInfo(BaseModel):
    """Карточка локального документа и причина совпадения."""

    document_id: UUID
    external_id: str
    source: str
    doc_type: str | None = None
    title: str
    number: str | None = None
    document_date: date | None = None
    publish_date: date | None = None
    authority: str | None = None
    region: str | None = None
    url: str | None = None
    match_kind: str = "number"
    score: float = Field(default=0.0, ge=0.0, le=1.0)
