"""LLM-генерация плана исправлений по отчёту."""

from pydantic import ValidationError

from ...core.config import get_settings
from ...core.exceptions.llm_error import LLMError
from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.fix_item import FixItem
from ...schemas.review.fix_plan import FixPlan
from ...schemas.review.fix_plan_batch import FixPlanBatch
from ...schemas.review.review_report import ReviewReport
from .client import LLMClient
from .prompts.fix_plan import FIX_SYSTEM_PROMPT, build_fix_prompt


class LLMFixPlanner:
    """Предлагает правки по находкам, но не меняет файл сам."""

    def __init__(self, client: LLMClient | None = None) -> None:
        self._client = client

    async def plan(
        self,
        report: ReviewReport,
        instruction: str | None = None,
    ) -> FixPlan:
        if not report.findings:
            return FixPlan(
                review_id=report.review_id,
                summary="Находок для исправления нет.",
                items=[],
            )
        client = self._client or LLMClient(get_settings())
        owns_client = self._client is None
        try:
            raw = await client.complete_json(
                system_prompt=FIX_SYSTEM_PROMPT,
                user_prompt=build_fix_prompt(report, instruction),
            )
            raw_items = raw.get("items")
            if isinstance(raw_items, list):
                for index, item in enumerate(raw_items, start=1):
                    if isinstance(item, dict):
                        item.setdefault("id", f"FIX-{index:03d}")
            parsed = FixPlanBatch.model_validate(raw)
        except (LLMError, ValidationError):
            return self._fallback(report)
        finally:
            if owns_client:
                await client.close()

        items: list[FixItem] = []
        for index, item in enumerate(parsed.items, start=1):
            items.append(
                item.model_copy(
                    update={
                        "id": f"FIX-{index:03d}",
                        "requires_legal_review": (
                            item.requires_legal_review
                            or item.suggested is None
                        ),
                    }
                )
            )
        return FixPlan(
            review_id=report.review_id,
            summary=parsed.summary or f"Предложено правок: {len(items)}.",
            items=items,
        )

    def _fallback(self, report: ReviewReport) -> FixPlan:
        recommendations = {
            recommendation.finding_id: recommendation
            for recommendation in report.recommendations
            if recommendation.finding_id
        }
        items: list[FixItem] = []
        for index, finding in enumerate(report.findings, start=1):
            if finding.severity is FindingSeverity.INFO:
                continue
            quote = finding.evidence[0].quote if finding.evidence else None
            recommendation = recommendations.get(finding.id)
            items.append(
                FixItem(
                    id=f"FIX-{len(items) + 1:03d}",
                    finding_id=finding.id,
                    recommendation_id=recommendation.id
                    if recommendation
                    else None,
                    title=finding.title,
                    target=(
                        finding.evidence[0].path
                        if finding.evidence
                        else None
                    ),
                    original=quote,
                    suggested=None,
                    explanation=(
                        recommendation.action
                        if recommendation
                        else finding.recommendation
                    ),
                    requires_legal_review=True,
                )
            )
        return FixPlan(
            review_id=report.review_id,
            summary=(
                "LLM недоступна. Ниже — находки, которые нужно исправить вручную."
            ),
            items=items,
        )
