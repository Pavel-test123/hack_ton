from pathlib import Path

import pytest

from docflow_agent.core.exceptions.llm_error import LLMError
from docflow_agent.infrastructure.llm.fix_planner import LLMFixPlanner
from docflow_agent.schemas.review.review_report import ReviewReport


def _report() -> ReviewReport:
    path = (
        Path(__file__).parent
        / "fixtures"
        / "review"
        / "review_report_example.json"
    )
    return ReviewReport.model_validate_json(path.read_text(encoding="utf-8"))


@pytest.mark.asyncio
async def test_fix_planner_builds_suggested_edits() -> None:
    class _FakeClient:
        async def complete_json(self, *, system_prompt, user_prompt):
            return {
                "summary": "Нужно выбрать единый срок отчётности.",
                "items": [
                    {
                        "finding_id": "F-001",
                        "recommendation_id": "REC-001",
                        "title": "Единый срок отчётности",
                        "target": "/clauses/2",
                        "original": "Отчёт предоставляется ежеквартально...",
                        "suggested": "Отчёт предоставляется ежемесячно...",
                        "explanation": "В документе два разных срока.",
                        "requires_legal_review": True,
                    }
                ],
            }

    plan = await LLMFixPlanner(_FakeClient()).plan(_report())

    assert plan.summary == "Нужно выбрать единый срок отчётности."
    assert len(plan.items) == 1
    assert plan.items[0].id == "FIX-001"
    assert plan.items[0].suggested
    assert plan.items[0].requires_legal_review is True


@pytest.mark.asyncio
async def test_fix_planner_falls_back_to_manual_items() -> None:
    class _FailingClient:
        async def complete_json(self, *, system_prompt, user_prompt):
            raise LLMError("LLM недоступна")

    plan = await LLMFixPlanner(_FailingClient()).plan(_report())

    assert len(plan.items) == 2
    assert all(item.suggested is None for item in plan.items)
    assert all(item.requires_legal_review is True for item in plan.items)
    assert "вручную" in plan.summary.lower()
