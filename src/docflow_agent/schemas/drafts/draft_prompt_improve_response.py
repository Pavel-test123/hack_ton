"""Улучшенное описание проекта акта."""

from pydantic import BaseModel


class DraftPromptImproveResponse(BaseModel):
    prompt: str
