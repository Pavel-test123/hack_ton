from typing import Any

import pytest

from docflow_agent.core.config import Settings
from docflow_agent.domain.analysis.importance_level import ImportanceLevel
from docflow_agent.infrastructure.llm.document_analyzer import LLMDocumentAnalyzer


class FakeClient:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    async def complete_json(self, *, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        return self._payload


def make_payload(*, critical_evidence: list[str], total: int = 95) -> dict[str, Any]:
    if total == 95:
        dimensions = {
            "legal_force": 20,
            "impact_scope": 20,
            "subject_significance": 20,
            "consequences": 15,
            "urgency": 10,
            "novelty": 5,
            "obligations": 5,
        }
    elif total == 65:
        dimensions = {
            "legal_force": 15,
            "impact_scope": 15,
            "subject_significance": 10,
            "consequences": 10,
            "urgency": 5,
            "novelty": 5,
            "obligations": 5,
        }
    else:
        raise ValueError("unsupported total")
    return {
        "dimensions": dimensions,
        "importance_type": "strategic",
        "importance_reason": "федеральный бюджет и безопасность",
        "critical_evidence": critical_evidence,
        "short_summary": "Кратко.",
        "detailed_summary": "## О документе\nФедеральный закон.\n## Суть\nБюджет.",
    }


@pytest.mark.asyncio
async def test_critical_with_valid_evidence() -> None:
    payload = make_payload(critical_evidence=["федеральный бюджет"])
    analyzer = LLMDocumentAnalyzer(
        FakeClient(payload),  # type: ignore[arg-type]
        Settings(llm_enabled=True, llm_api_key="test"),
    )

    result = await analyzer.analyze(
        title="О федеральном бюджете на 2027 год",
        text="Утверждён федеральный бюджет на 2027 год.",
        doc_type="Федеральный закон",
        authority="Государственная Дума",
        region="Российская Федерация",
    )

    assert result.importance is ImportanceLevel.CRITICAL
    assert result.importance_score == 95
    assert "critical подтверждён" in result.importance_reason


@pytest.mark.asyncio
async def test_critical_without_evidence_is_downgraded() -> None:
    payload = make_payload(critical_evidence=[])
    analyzer = LLMDocumentAnalyzer(
        FakeClient(payload),  # type: ignore[arg-type]
        Settings(llm_enabled=True, llm_api_key="test"),
    )

    result = await analyzer.analyze(
        title="О федеральном бюджете на 2027 год",
        text="Утверждён федеральный бюджет на 2027 год.",
        doc_type="Федеральный закон",
        authority="Государственная Дума",
        region="Российская Федерация",
    )

    assert result.importance is ImportanceLevel.IMPORTANT
    assert result.importance_score == 95
    assert "critical понижен" in result.importance_reason
    assert "score сохранён" in result.importance_reason


@pytest.mark.asyncio
async def test_critical_with_paraphrased_evidence() -> None:
    payload = make_payload(critical_evidence=["условия чрезвычайной ситуации"])
    analyzer = LLMDocumentAnalyzer(
        FakeClient(payload),  # type: ignore[arg-type]
        Settings(llm_enabled=True, llm_api_key="test"),
    )

    result = await analyzer.analyze(
        title="О работе энергосистемы",
        text="Документ вводит правила работы в условиях чрезвычайной ситуации.",
        doc_type="Постановление",
        authority="Правительство Российской Федерации",
        region="Российская Федерация",
    )

    assert result.importance is ImportanceLevel.CRITICAL
    assert result.importance_score == 95


@pytest.mark.asyncio
async def test_non_critical_score_stays_important() -> None:
    payload = make_payload(critical_evidence=[], total=65)
    analyzer = LLMDocumentAnalyzer(
        FakeClient(payload),  # type: ignore[arg-type]
        Settings(llm_enabled=True, llm_api_key="test"),
    )

    result = await analyzer.analyze(
        title="О порядке предоставления субсидии",
        text="Утверждён порядок предоставления субсидии.",
        doc_type="Постановление",
        authority="Правительство Калининградской области",
        region="Калининградская область",
    )

    assert result.importance is ImportanceLevel.IMPORTANT
    assert result.importance_score == 65
