"""Внутренний результат ответа на вопрос о документе."""

from typing import Literal

from pydantic import BaseModel, Field


class DocumentAnswerDraft(BaseModel):
    """Ответ до привязки к карточке документа."""

    answer: str
    method: Literal["llm", "extractive"]
    quotes: list[str] = Field(default_factory=list)
    suggested_questions: list[str] = Field(default_factory=list)
