"""Ответы пользователя на вопросы по недостающим полям."""

from pydantic import BaseModel, Field


class DraftAnswerRequest(BaseModel):
    """Ответы в формате JSON Pointer → значение."""

    answers: dict[str, str] = Field(min_length=1)
