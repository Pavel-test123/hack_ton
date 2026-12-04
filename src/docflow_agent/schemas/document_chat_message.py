"""Сообщение диалога с ИИ-агентом о документе."""

from typing import Literal

from pydantic import BaseModel, Field


class DocumentChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)
