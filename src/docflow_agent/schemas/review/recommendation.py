"""Рекомендация по устранению находки."""

from pydantic import BaseModel, Field

from .recommendation_priority import RecommendationPriority
from .recommendation_status import RecommendationStatus


class Recommendation(BaseModel):
    """Действие, которое предлагается пользователю или юристу."""

    id: str = Field(min_length=1)
    finding_id: str | None = None
    finding_ids: list[str] = Field(default_factory=list)
    priority: RecommendationPriority = RecommendationPriority.IMPORTANT
    action: str = Field(min_length=1)
    target: str | None = None
    targets: list[str] = Field(default_factory=list)
    rationale: str | None = None
    suggested_text: str | None = None
    requires_legal_review: bool = False
    status: RecommendationStatus = RecommendationStatus.PROPOSED
