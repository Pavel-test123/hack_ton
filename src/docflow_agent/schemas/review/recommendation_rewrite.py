"""Переписанная рекомендация от LLM."""

from pydantic import BaseModel, Field


class RecommendationRewrite(BaseModel):
    """Человеческая формулировка рекомендации."""

    id: str = Field(min_length=1)
    action: str = Field(min_length=1)
    rationale: str | None = None
