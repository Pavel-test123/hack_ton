from typing import Any

import pytest

from docflow_agent.core.config import Settings
from docflow_agent.core.exceptions.press_release_generation_error import (
    PressReleaseGenerationError,
)
from docflow_agent.infrastructure.drafts.press_release_generator import (
    PressReleaseGenerator,
)
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_document import DraftDocument
from docflow_agent.schemas.drafts.draft_type import DraftType
from docflow_agent.schemas.drafts.press_release_tone import PressReleaseTone


class FakeLLMClient:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = responses
        self.calls = 0
        self.last_user_prompt = ""

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        self.calls += 1
        self.last_user_prompt = user_prompt
        return self._responses.pop(0)


def _settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        llm_enabled=True,
        llm_api_key="test-key",
    )


def _document() -> DraftDocument:
    payload = DraftTemplateCatalog().get_template(DraftType.GOVERNMENT_RESOLUTION)
    payload.update(
        {
            "title": "О мерах поддержки семей",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить порядок предоставления поддержки.",
                }
            ],
            "executor": {
                "full_name": "Петров Пётр Петрович",
                "phone": "+7 (4012) 00-00-00",
            },
            "signature_block": {
                "position": "Губернатор Калининградской области",
                "name": "И.И. Иванов",
            },
        }
    )
    return DraftDocument.model_validate(payload)


def _valid_release() -> dict[str, Any]:
    return {
        "headline": "В регионе вводят новые меры поддержки семей",
        "lead": "Правительство области утвердило порядок предоставления поддержки.",
        "body": ["Меры касаются семей с детьми."],
        "key_facts": ["Утверждён порядок предоставления поддержки"],
        "quote": None,
        "contacts": {
            "name": "Петров Пётр Петрович",
            "phone": "+7 (4012) 00-00-00",
        },
        "hashtags": [],
        "missing_info": [],
    }


async def test_generator_forces_tone_and_normalizes_fields() -> None:
    raw = _valid_release()
    raw["tone"] = "social"
    raw["quote"] = "не объект"
    raw["contacts"] = "не объект"
    raw["hashtags"] = "не список"
    client = FakeLLMClient([raw])
    generator = PressReleaseGenerator(client, _settings())  # type: ignore[arg-type]

    release = await generator.generate(
        document=_document(),
        tone=PressReleaseTone.OFFICIAL,
    )

    assert release.tone is PressReleaseTone.OFFICIAL
    assert release.quote is None
    assert release.contacts is None
    assert release.hashtags == []
    assert client.calls == 1


async def test_generator_uses_social_prompt() -> None:
    client = FakeLLMClient([_valid_release()])
    generator = PressReleaseGenerator(client, _settings())  # type: ignore[arg-type]

    release = await generator.generate(
        document=_document(),
        tone=PressReleaseTone.SOCIAL,
        instruction="Сделай акцент на семьях с детьми.",
    )

    assert release.tone is PressReleaseTone.SOCIAL
    assert "короткий пост" in client.last_user_prompt
    assert "Сделай акцент на семьях с детьми." in client.last_user_prompt
    assert "не выдумывай" in client.last_user_prompt.lower()


async def test_generator_repairs_invalid_json_once() -> None:
    client = FakeLLMClient([{"headline": "", "lead": ""}, _valid_release()])
    generator = PressReleaseGenerator(client, _settings())  # type: ignore[arg-type]

    release = await generator.generate(
        document=_document(),
        tone=PressReleaseTone.OFFICIAL,
    )

    assert release.headline.startswith("В регионе")
    assert client.calls == 2


async def test_generator_requires_llm_configuration() -> None:
    generator = PressReleaseGenerator(
        FakeLLMClient([]),  # type: ignore[arg-type]
        Settings(
            database_url="postgresql+asyncpg://u:p@localhost/db",
            llm_enabled=False,
        ),
    )

    with pytest.raises(PressReleaseGenerationError):
        await generator.generate(
            document=_document(),
            tone=PressReleaseTone.OFFICIAL,
        )
