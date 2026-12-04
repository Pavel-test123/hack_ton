"""Создание заметки к документу."""

from pydantic import BaseModel, Field


class DocumentNoteCreate(BaseModel):
    """Текст заметки и необязательная привязка к фрагменту."""

    text: str = Field(min_length=1, max_length=5000)
    quote: str | None = Field(default=None, max_length=10_000)
    start_offset: int | None = Field(default=None, ge=0)
    end_offset: int | None = Field(default=None, ge=0)
    page: int | None = Field(default=None, ge=1)
