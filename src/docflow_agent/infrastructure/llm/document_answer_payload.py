"""Схема JSON-ответа LLM на вопрос о документе."""

from pydantic import BaseModel, Field


class LLMDocumentAnswerPayload(BaseModel):
    answer: str = Field(min_length=1, max_length=6000)
    quotes: list[str] = Field(default_factory=list, max_length=8)
    suggested_questions: list[str] = Field(default_factory=list, max_length=4)
