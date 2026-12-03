"""Базовая ошибка документа."""

from .base import AppError


class DocumentError(AppError):
    code = "document_error"
    http_status = 400
    message = "Ошибка обработки документа"
