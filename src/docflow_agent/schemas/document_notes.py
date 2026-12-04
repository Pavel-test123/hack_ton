"""Список заметок к документу."""

from pydantic import BaseModel, Field

from .document_note import DocumentNote


class DocumentNotes(BaseModel):
    """Все заметки выбранного документа."""

    items: list[DocumentNote] = Field(default_factory=list)
    total: int = 0
