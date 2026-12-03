"""Детальное представление документа."""

from typing import Any

from pydantic import Field

from .document_read import DocumentRead


class DocumentDetail(DocumentRead):
    text: str | None = None
    raw_meta: dict[str, Any] = Field(default_factory=dict)
