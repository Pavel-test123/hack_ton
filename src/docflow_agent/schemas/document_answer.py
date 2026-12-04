"""Ответ ИИ-агента на вопрос о документе."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class DocumentAnswer(BaseModel):
    document_id: UUID
    document_title: str
    question: str
    answer: str
    method: Literal["llm", "extractive"]
    quotes: list[str] = Field(default_factory=list)
    suggested_questions: list[str] = Field(default_factory=list)
