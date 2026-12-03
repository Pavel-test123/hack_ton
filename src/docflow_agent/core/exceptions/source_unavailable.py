"""Источник документов недоступен."""

from .document_error import DocumentError


class SourceUnavailable(DocumentError):
    code = "source_unavailable"
    http_status = 502
    message = "Источник документов временно недоступен"
