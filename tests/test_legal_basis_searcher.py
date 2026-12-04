from typing import Any

from docflow_agent.core.config import Settings
from docflow_agent.infrastructure.llm.legal_basis_searcher import (
    LLMLegalBasisSearcher,
)


class FakeClient:
    def __init__(self, response: dict[str, Any]) -> None:
        self._response = response

    async def complete_json(self, *, system_prompt: str, user_prompt: str):
        return self._response


async def test_searcher_filters_and_deduplicates_candidates() -> None:
    client = FakeClient(
        {
            "candidates": [
                {
                    "act_type": "Федеральный закон",
                    "number": "498-ФЗ",
                    "date": "2018-12-27",
                    "title": "Об ответственном обращении с животными",
                    "confidence": 0.9,
                },
                {
                    "act_type": "Федеральный закон",
                    "number": "498-ФЗ",
                    "date": "2018-12-27",
                    "title": "Об ответственном обращении с животными",
                    "confidence": 0.8,
                },
                {
                    "act_type": "Федеральный закон",
                    "number": "999-ФЗ",
                    "date": "2020-01-01",
                    "title": "О несуществующем предмете",
                    "confidence": 0.1,
                },
            ]
        }
    )
    searcher = LLMLegalBasisSearcher(
        client,  # type: ignore[arg-type]
        Settings(llm_enabled=True, llm_api_key="test-key"),
    )

    candidates = await searcher.search(text="Регулирование выгула собак")

    assert len(candidates) == 1
    assert candidates[0].number == "498-ФЗ"


async def test_searcher_returns_empty_when_llm_disabled() -> None:
    searcher = LLMLegalBasisSearcher(
        FakeClient({}),  # type: ignore[arg-type]
        Settings(llm_enabled=False),
    )

    assert await searcher.search(text="Регулирование выгула собак") == []
