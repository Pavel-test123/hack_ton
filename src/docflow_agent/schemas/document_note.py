"""Заметка к распознанному документу."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from .document_note_status import DocumentNoteStatus


class DocumentNote(BaseModel):
    """Заметка, привязанная к документу или его фрагменту."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    author: str
    text: str
    quote: str | None = None
    start_offset: int | None = None
    end_offset: int | None = None
    page: int | None = None
    status: DocumentNoteStatus = DocumentNoteStatus.OPEN
    created_at: datetime
    updated_at: datetime
