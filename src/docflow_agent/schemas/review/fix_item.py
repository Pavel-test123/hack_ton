"""Конкретная правка, предложенная ИИ."""

from pydantic import BaseModel, Field


class FixItem(BaseModel):
    """Фрагмент, который предлагается заменить."""

    id: str = Field(default="FIX-000", min_length=1)
    finding_id: str | None = None
    recommendation_id: str | None = None
    title: str = Field(min_length=1)
    target: str | None = None
    original: str | None = None
    suggested: str | None = None
    explanation: str | None = None
    requires_legal_review: bool = False
