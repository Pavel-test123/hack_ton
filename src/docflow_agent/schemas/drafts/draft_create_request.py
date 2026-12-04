"""Запрос на создание проекта акта."""

import re
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from .draft_type import DraftType

_ISO_DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


class DraftCreateRequest(BaseModel):
    """Структурированные ответы пользователя для генерации."""

    document_type: DraftType
    subtype: str | None = Field(
        default=None,
        max_length=64,
        description="Необязательный подтип шаблона, например amendment.",
    )
    preamble: str = Field(
        min_length=10,
        max_length=20000,
        description="Преамбула документа.",
    )
    body: str = Field(
        min_length=10,
        max_length=40000,
        description="Суть документа: пункты постановляющей части.",
    )
    conclusion: str = Field(
        min_length=10,
        max_length=20000,
        description="Заключительные положения.",
    )
    draft_year: int | None = Field(default=None, ge=2020, le=2100)
    document_date: str | None = Field(
        default=None,
        max_length=64,
        description="Дата акта, например 04.12.2026.",
    )
    registration_number: str | None = Field(
        default=None,
        max_length=64,
        description="Регистрационный номер акта, например 123-п.",
    )
    place: str | None = Field(
        default=None,
        max_length=255,
        description="Место издания, по умолчанию Калининград.",
    )
    deadline: str | None = Field(
        default=None,
        description="Срок исполнения или сдачи проекта, если он известен.",
    )
    title: str | None = Field(default=None, max_length=1000)
    executor_name: str | None = Field(default=None, max_length=255)
    executor_phone: str | None = Field(default=None, max_length=64)
    executor_department: str | None = Field(default=None, max_length=512)
    signer_position: str | None = Field(default=None, max_length=512)
    signer_name: str | None = Field(default=None, max_length=255)
    attachments_note: str | None = Field(default=None, max_length=10000)
    example_text: str | None = Field(
        default=None,
        max_length=30000,
        description="Текст примера документа для стиля и структуры.",
    )
    basis_document_ids: list[UUID] = Field(
        default_factory=list,
        max_length=10,
        description=(
            "ID документов из общей библиотеки, которые нужно использовать "
            "как правовые основания проекта."
        ),
    )

    @field_validator("document_date")
    @classmethod
    def _normalize_date(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        if not text:
            return None
        match = _ISO_DATE_RE.fullmatch(text)
        if match:
            year, month, day = match.groups()
            return f"{day}.{month}.{year}"
        return text

    @field_validator("registration_number", "place", "subtype")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None
