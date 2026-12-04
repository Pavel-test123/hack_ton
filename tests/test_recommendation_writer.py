import pytest

from docflow_agent.core.exceptions.llm_error import LLMError
from docflow_agent.infrastructure.llm.recommendation_writer import (
    LLMRecommendationWriter,
)
from docflow_agent.schemas.review.evidence_source import EvidenceSource
from docflow_agent.schemas.review.finding_evidence import FindingEvidence
from docflow_agent.schemas.review.finding_severity import FindingSeverity
from docflow_agent.schemas.review.recommendation import Recommendation
from docflow_agent.schemas.review.recommendation_priority import RecommendationPriority
from docflow_agent.schemas.review.review_category import ReviewCategory
from docflow_agent.schemas.review.review_finding import ReviewFinding


def _recommendation() -> Recommendation:
    return Recommendation(
        id="REC-001",
        finding_id="F-001",
        finding_ids=["F-001"],
        priority=RecommendationPriority.IMPORTANT,
        action="Сверить фрагмент с исходным PDF.",
        target="/clauses/0",
        targets=["/clauses/0"],
        rationale="Возможен OCR-артефакт.",
    )


def _finding() -> ReviewFinding:
    return ReviewFinding(
        id="F-001",
        category=ReviewCategory.LEXICAL,
        type="OCR_ARTIFACT",
        severity=FindingSeverity.MINOR,
        title="Артефакт OCR",
        evidence=[
            FindingEvidence(
                source=EvidenceSource.DOCUMENT,
                quote="поста но вля е т",
                path="/clauses/0",
            )
        ],
        explanation="Слово разорвано пробелами.",
    )


@pytest.mark.asyncio
async def test_writer_rewrites_action_and_rationale() -> None:
    class _FakeClient:
        async def complete_json(self, *, system_prompt, user_prompt):
            return {
                "recommendations": [
                    {
                        "id": "REC-001",
                        "action": "Проверьте первый пункт по оригиналу PDF.",
                        "rationale": (
                            "В скане слово может быть разорвано пробелами, "
                            "поэтому его стоит сверить с бумажным оригиналом."
                        ),
                    }
                ]
            }

    result = await LLMRecommendationWriter(_FakeClient()).rewrite(
        [_recommendation()],
        [_finding()],
    )

    assert result[0].action == "Проверьте первый пункт по оригиналу PDF."
    assert result[0].rationale and "бумажным оригиналом" in result[0].rationale
    assert result[0].targets == ["/clauses/0"]
    assert result[0].finding_ids == ["F-001"]
    assert result[0].priority is RecommendationPriority.IMPORTANT


@pytest.mark.asyncio
async def test_writer_falls_back_on_llm_error() -> None:
    class _FailingClient:
        async def complete_json(self, *, system_prompt, user_prompt):
            raise LLMError("LLM недоступна")

    original = [_recommendation()]
    result = await LLMRecommendationWriter(_FailingClient()).rewrite(
        original,
        [_finding()],
    )

    assert result == original


@pytest.mark.asyncio
async def test_writer_returns_empty_for_empty_recommendations() -> None:
    assert await LLMRecommendationWriter().rewrite([], []) == []
