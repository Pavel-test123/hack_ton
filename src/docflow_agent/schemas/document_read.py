"""Публичное представление документа."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from ..domain.analysis.importance_level import ImportanceLevel
from ..domain.analysis.importance_type import ImportanceType


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source: str
    external_id: str
    doc_type: str | None = None
    title: str
    number: str | None = None
    document_date: date | None = None
    publish_date: date | None = None
    authority: str | None = None
    region: str | None = None
    url: str | None = None
    file_url: str | None = None
    mime_type: str | None = None
    needs_ocr: bool = False
    status: str = "parsed"

    importance: ImportanceLevel | None = None
    importance_score: int | None = None
    importance_type: ImportanceType | None = None
    importance_reason: str | None = None
    summary: str | None = None
    short_summary: str | None = None
    detailed_summary: str | None = None
    analysis_status: str = "pending"
    analysis_method: str | None = None
    analysis_error: str | None = None
    analyzed_at: datetime | None = None

    created_at: datetime
    updated_at: datetime
