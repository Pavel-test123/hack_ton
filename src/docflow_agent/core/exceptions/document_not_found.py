"""Документ не найден."""

from .document_error import DocumentError


class DocumentNotFound(DocumentError):
    code = "document_not_found"
    http_status = 404
    message = "Документ не найден"
