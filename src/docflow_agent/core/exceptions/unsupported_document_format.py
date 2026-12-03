"""Неподдерживаемый формат документа."""

from .document_error import DocumentError


class UnsupportedDocumentFormat(DocumentError):
    code = "unsupported_document_format"
    http_status = 415
    message = "Формат документа не поддерживается"
