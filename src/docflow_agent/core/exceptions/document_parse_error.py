"""Ошибка извлечения текста из документа."""

from .document_error import DocumentError


class DocumentParseError(DocumentError):
    code = "document_parse_error"
    http_status = 422
    message = "Не удалось извлечь текст из документа"
