"""Запрос на создание проекта акта."""

import re

from pydantic import BaseModel, Field, field_validator, model_validator

from .draft_type import DraftType

_ISO_DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
_VALIDITY_RE = re.compile(
    r"(\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4})"
    r"|(\d{1,2}\s+[а-яё]+\s+\d{4})"
    r"|(\d{4}\s*(?:год|г\.?))",
    re.IGNORECASE,
)


class DraftCreateRequest(BaseModel):
    """Минимальные ответы пользователя для первой генерации."""

    document_type: DraftType
    prompt: str = Field(
        min_length=10,
        max_length=20000,
        description="Что должно быть в документе: суть поручения свободным текстом.",
    )
    draft_year: int | None = Field(default=None, ge=2020, le=2100)
    structured: bool = Field(
        default=False,
        description="Структурированный режим: преамбула, суть и заключение.",
    )
    preamble: str | None = Field(
        default=None,
        max_length=20000,
        description="Преамбула и правовое основание.",
    )
    body: str | None = Field(
        default=None,
        max_length=40000,
        description="Суть документа: пункты постановляющей части.",
    )
    conclusion: str | None = Field(
        default=None,
        max_length=20000,
        description="Заключительные положения.",
    )
    validity_term: str | None = Field(
        default=None,
        max_length=255,
        description="Срок действия или продление действия акта.",
    )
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
    legal_bases: str | None = Field(default=None, max_length=10000)
    attachments_note: str | None = Field(default=None, max_length=10000)
    extra_requirements: str | None = Field(default=None, max_length=10000)
    example_text: str | None = Field(
        default=None,
        max_length=30000,
        description="Текст примера документа для стиля и структуры.",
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

    @field_validator("registration_number", "place")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None

    @field_validator("validity_term")
    @classmethod
    def _validate_validity_term(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        if not text:
            return None
        if text.casefold() in {"бессрочно", "бессрочный"}:
            return text
        if not _VALIDITY_RE.search(text):
            raise ValueError(
                "Срок действия укажите как «до 31.12.2027» "
                "или «с 01.01.2027 по 31.12.2027»."
            )
        return text

    @model_validator(mode="after")
    def _validate_structured_parts(self) -> "DraftCreateRequest":
        if not self.structured:
            return self
        missing = [
            name
            for name in ("preamble", "body", "conclusion")
            if len((getattr(self, name) or "").strip()) < 10
        ]
        if missing:
            raise ValueError(
                "Для структурированной генерации заполните разделы: "
                + ", ".join(missing)
            )
        return self
