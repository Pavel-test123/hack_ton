"""Запрос на улучшение описания проекта акта."""

from pydantic import BaseModel, Field

from .draft_type import DraftType


class DraftPromptImproveRequest(BaseModel):
    document_type: DraftType
    prompt: str = Field(min_length=10, max_length=20000)
