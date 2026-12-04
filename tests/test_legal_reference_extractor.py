from typing import Any

from docflow_agent.core.config import Settings
from docflow_agent.infrastructure.drafts.legal_reference_extractor import (
    LegalReferenceExtractor,
)
from docflow_agent.schemas.drafts.draft_create_request import DraftCreateRequest
from docflow_agent.schemas.drafts.draft_type import DraftType


class FakeLLMClient:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload
        self.calls = 0

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        self.calls += 1
        return self._payload


def _request() -> DraftCreateRequest:
    return DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В соответствии с законодательством об информации.",
        body="1. Утвердить порядок защиты информации в информационных системах.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
        title="О защите информации",
    )


async def test_extractor_uses_llm() -> None:
    client = FakeLLMClient(
        {
            "references": [
                {
                    "act_type": "Федеральный закон",
                    "number": "149-ФЗ",
                    "title": "О защите информации",
                }
            ],
            "search_queries": ["защита информации", "информационные технологии"],
        }
    )
    extractor = LegalReferenceExtractor(
        client,  # type: ignore[arg-type]
        Settings(llm_enabled=True, llm_api_key="test"),
    )

    result = await extractor.extract(_request())

    assert len(result.references) == 1
    assert result.references[0].number == "149-ФЗ"
    assert result.search_queries == [
        "защита информации",
        "информационные технологии",
    ]
    assert client.calls == 1


async def test_extractor_falls_back_without_llm() -> None:
    extractor = LegalReferenceExtractor(
        FakeLLMClient({}),  # type: ignore[arg-type]
        Settings(llm_enabled=False),
    )

    result = await extractor.extract(_request())

    assert result.references == []
    assert result.search_queries
