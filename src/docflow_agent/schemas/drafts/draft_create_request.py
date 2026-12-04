"""Запрос на создание проекта акта."""

from pydantic import BaseModel, Field

from .draft_type import DraftType


class DraftCreateRequest(BaseModel):
    """Минимальные ответы пользователя для первой генерации."""

    document_type: DraftType
    prompt: str = Field(
        min_length=10,
        max_length=20000,
        description="Что должно быть в документе: суть поручения свободным текстом.",
    )
    draft_year: int | None = Field(default=None, ge=2020, le=2100)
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
