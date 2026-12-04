"""Вопрос ИИ-агенту о конкретном документе."""

from pydantic import BaseModel, Field, field_validator

from .document_chat_message import DocumentChatMessage


class DocumentQuestion(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    history: list[DocumentChatMessage] = Field(default_factory=list, max_length=12)

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        question = value.strip()
        if len(question) < 2:
            raise ValueError("Вопрос слишком короткий")
        return question
