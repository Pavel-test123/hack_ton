"""Ошибки документов (реэкспорт)."""

from .document_error import DocumentError
from .document_not_found import DocumentNotFound
from .document_parse_error import DocumentParseError
from .unsupported_document_format import UnsupportedDocumentFormat

__all__ = [
    "DocumentError",
    "DocumentNotFound",
    "DocumentParseError",
    "UnsupportedDocumentFormat",
]
