"""Документ, извлечённый из внешнего источника."""

from datetime import date
from typing import Any

from pydantic import BaseModel, Field


class ParsedDocument(BaseModel):
    source: str
    external_id: str
    title: str
    doc_type: str | None = None
    number: str | None = None
    document_date: date | None = None
    publish_date: date | None = None
    authority: str | None = None
    region: str | None = None
    url: str | None = None
    file_url: str | None = None
    mime_type: str | None = None
    text: str | None = None
    needs_ocr: bool = False
    has_attachments: bool = False
    raw_meta: dict[str, Any] = Field(default_factory=dict)
