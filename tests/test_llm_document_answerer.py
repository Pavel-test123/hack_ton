from typing import Any

import pytest
from pydantic import ValidationError

from docflow_agent.core.config import Settings
from docflow_agent.infrastructure.llm.document_answerer import DocumentAnswerer

TEXT = (
    "Постановление вступает в силу с 1 января 2027 года. "
    "Субсидии предоставляются юридическим лицам."
)


class FakeClient:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        return self._payload


def make_answerer(payload: dict[str, Any]) -> DocumentAnswerer:
    return DocumentAnswerer(
        FakeClient(payload),  # type: ignore[arg-type]
        Settings(llm_enabled=True, llm_api_key="test"),
    )


@pytest.mark.asyncio
async def test_llm_answer_filters_quotes_missing_from_document() -> None:
    answerer = make_answerer(
        {
            "answer": "Документ вступает в силу с 1 января 2027 года.",
            "quotes": [
                "Постановление вступает в силу с 1 января 2027 года.",
                "Такой цитаты в документе нет.",
            ],
            "suggested_questions": ["Кого касаются субсидии?", " "],
        }
    )

    result = await answerer.answer(
        title="О субсидиях",
        metadata="Постановление № 12",
        text=TEXT,
        question="Когда документ вступает в силу?",
        history=[("user", "О чём документ?"), ("assistant", "О субсидиях.")],
    )

    assert result.method == "llm"
    assert result.quotes == [
        "Постановление вступает в силу с 1 января 2027 года."
    ]
    assert result.suggested_questions == ["Кого касаются субсидии?"]


@pytest.mark.asyncio
async def test_llm_empty_answer_is_invalid() -> None:
    answerer = make_answerer(
        {"answer": "", "quotes": [], "suggested_questions": []}
    )

    with pytest.raises(ValidationError):
        await answerer.answer(
            title="О субсидиях",
            metadata="",
            text=TEXT,
            question="Когда документ вступает в силу?",
            history=[],
        )
