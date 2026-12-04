from typing import Any

import pytest

from docflow_agent.core.config import Settings
from docflow_agent.core.exceptions.draft_generation_error import DraftGenerationError
from docflow_agent.infrastructure.drafts.draft_generator import DraftGenerator
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_create_request import DraftCreateRequest
from docflow_agent.schemas.drafts.draft_type import DraftType


class FakeLLMClient:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = responses
        self.calls = 0

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        self.calls += 1
        return self._responses.pop(0)


def _settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        llm_enabled=True,
        llm_api_key="test-key",
    )


async def test_generator_forces_template_metadata() -> None:
    catalog = DraftTemplateCatalog()
    payload = catalog.get_template(DraftType.GOVERNOR_ORDER)
    payload.update(
        {
            "document_type": "wrong_type",
            "issuer": "Неверный орган",
            "place": "Москва",
            "document_date": "2026-01-01",
            "registration_number": "123",
            "title": "О мерах поддержки",
            "clauses": [{"id": "clause-1", "number": 1, "text": "Утвердить план."}],
        }
    )
    client = FakeLLMClient([payload])
    generator = DraftGenerator(client, catalog, _settings())  # type: ignore[arg-type]
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNOR_ORDER,
        preamble="В соответствии с действующим законодательством.",
        body="1. Утвердить план мероприятий по поддержке граждан.",
        conclusion="Настоящее распоряжение вступает в силу со дня подписания.",
    )

    document = await generator.generate(request)

    assert document.document_type is DraftType.GOVERNOR_ORDER
    assert document.issuer == "Губернатор Калининградской области"
    assert document.place == "Калининград"
    assert document.document_date is None
    assert document.registration_number is None
    assert client.calls == 1


async def test_generator_repairs_invalid_json_once() -> None:
    catalog = DraftTemplateCatalog()
    valid = catalog.get_template(DraftType.GOVERNMENT_ORDER)
    valid["title"] = "О создании рабочей группы"
    client = FakeLLMClient([{"title": {"bad": "object"}}, valid])
    generator = DraftGenerator(client, catalog, _settings())  # type: ignore[arg-type]
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_ORDER,
        preamble="В целях организации работы межведомственной группы.",
        body="1. Создать рабочую группу по вопросам реализации проекта.",
        conclusion="Настоящее распоряжение вступает в силу со дня подписания.",
    )

    document = await generator.generate(request)

    assert document.title == "О создании рабочей группы"
    assert client.calls == 2


async def test_generator_requires_llm_configuration() -> None:
    catalog = DraftTemplateCatalog()
    generator = DraftGenerator(
        FakeLLMClient([]),  # type: ignore[arg-type]
        catalog,
        Settings(
            database_url="postgresql+asyncpg://u:p@localhost/db",
            llm_enabled=False,
        ),
    )
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNOR_ORDER,
        preamble="В соответствии с действующим законодательством.",
        body="1. Утвердить план мероприятий по поддержке граждан.",
        conclusion="Настоящее распоряжение вступает в силу со дня подписания.",
    )

    with pytest.raises(DraftGenerationError):
        await generator.generate(request)


async def test_generator_applies_document_metadata_from_request() -> None:
    catalog = DraftTemplateCatalog()
    payload = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    payload.update(
        {
            "title": "О мерах поддержки семей",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить порядок предоставления мер поддержки.",
                }
            ],
        }
    )
    client = FakeLLMClient([payload])
    generator = DraftGenerator(client, catalog, _settings())  # type: ignore[arg-type]
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В целях поддержки семей с детьми.",
        body="1. Утвердить порядок предоставления мер поддержки семьям.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
        document_date="2026-12-04",
        registration_number="123-п",
        place="Калининград",
    )

    document = await generator.generate(request)

    assert document.document_date == "04.12.2026"
    assert document.registration_number == "123-п"
    assert document.place == "Калининград"
