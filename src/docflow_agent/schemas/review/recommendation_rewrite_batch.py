"""Batch ответа LLM по рекомендациям."""

from pydantic import BaseModel, Field

from .recommendation_rewrite import RecommendationRewrite


class RecommendationRewriteBatch(BaseModel):
    """Контейнер переписанных рекомендаций."""

    recommendations: list[RecommendationRewrite] = Field(default_factory=list)
