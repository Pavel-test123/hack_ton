"""Реквизиты и источник нормализованного акта."""

from pydantic import BaseModel


class ActMetadata(BaseModel):
    """Метаданные, извлечённые из шапки и подписи документа."""

    issuer: str | None = None
    printed_kind: str | None = None
    document_date: str | None = None
    registration_number: str | None = None
    place: str | None = None
    title: str | None = None
    preamble: str | None = None
    source_file: str | None = None
    source_hash: str | None = None
    source_url: str | None = None
    language: str = "ru"
