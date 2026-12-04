"""LLM-переписывание рекомендаций в человеческом стиле."""

from pydantic import ValidationError

from ...core.config import get_settings
from ...core.exceptions.llm_error import LLMError
from ...schemas.review.recommendation import Recommendation
from ...schemas.review.recommendation_rewrite_batch import RecommendationRewriteBatch
from ...schemas.review.review_finding import ReviewFinding
from .client import LLMClient
from .prompts.recommendation_rewrite import (
    RECOMMENDATION_SYSTEM_PROMPT,
    build_recommendation_rewrite_prompt,
)


class LLMRecommendationWriter:
    """Переписывает технические рекомендации человеческим языком."""

    def __init__(self, client: LLMClient | None = None) -> None:
        self._client = client

    async def rewrite(
        self,
        recommendations: list[Recommendation],
        findings: list[ReviewFinding],
    ) -> list[Recommendation]:
        if not recommendations:
            return []
        client = self._client or LLMClient(get_settings())
        owns_client = self._client is None
        try:
            raw = await client.complete_json(
                system_prompt=RECOMMENDATION_SYSTEM_PROMPT,
                user_prompt=build_recommendation_rewrite_prompt(
                    recommendations,
                    findings,
                ),
            )
            parsed = RecommendationRewriteBatch.model_validate(raw)
        except (LLMError, ValidationError):
            return recommendations
        finally:
            if owns_client:
                await client.close()

        by_id = {item.id: item for item in parsed.recommendations}
        rewritten: list[Recommendation] = []
        for recommendation in recommendations:
            replacement = by_id.get(recommendation.id)
            if replacement is None:
                rewritten.append(recommendation)
                continue
            rewritten.append(
                recommendation.model_copy(
                    update={
                        "action": replacement.action,
                        "rationale": (
                            replacement.rationale
                            or recommendation.rationale
                        ),
                    }
                )
            )
        return rewritten
