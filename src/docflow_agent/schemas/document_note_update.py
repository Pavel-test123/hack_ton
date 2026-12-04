"""Изменение заметки к документу."""

from pydantic import BaseModel, Field

from .document_note_status import DocumentNoteStatus


class DocumentNoteUpdate(BaseModel):
    """Можно изменить текст заметки и её статус."""

    text: str | None = Field(default=None, min_length=1, max_length=5000)
    status: DocumentNoteStatus | None = None
