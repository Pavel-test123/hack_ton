"""Запрос на генерацию плана исправлений."""

from pydantic import BaseModel, Field


class FixRequest(BaseModel):
    """Необязательная инструкция, что именно исправить."""

    instruction: str | None = Field(default=None, max_length=5000)
