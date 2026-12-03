"""Список документов с пагинацией."""

from pydantic import BaseModel

from .document_read import DocumentRead


class DocumentList(BaseModel):
    items: list[DocumentRead]
    total: int
    limit: int
    offset: int
