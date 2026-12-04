"""Представление проекта акта для API."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from .draft_document import DraftDocument
from .draft_type import DraftType


class DraftRead(BaseModel):
    """Черновик, его JSON и ссылка на PDF."""

    id: UUID
    document_type: DraftType
    status: str
    version: int
    title: str | None = None
    issuer: str
    payload: DraftDocument
    pdf_url: str | None = None
    docx_url: str | None = None
    created_at: datetime
    updated_at: datetime
