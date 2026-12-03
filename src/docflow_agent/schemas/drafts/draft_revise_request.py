"""Запрос на доработку проекта акта."""

from pydantic import BaseModel, Field


class DraftReviseRequest(BaseModel):
    """Свободная инструкция, что именно изменить."""

    instruction: str = Field(min_length=3, max_length=10000)
