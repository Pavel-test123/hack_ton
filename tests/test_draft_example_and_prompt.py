from typing import Any

import pytest

from docflow_agent.core.config import Settings
from docflow_agent.core.exceptions.unsupported_document_format import (
    UnsupportedDocumentFormat,
)
from docflow_agent.domain.use_cases.extract_draft_example import (
    ExtractDraftExampleUseCase,
)
from docflow_agent.domain.use_cases.improve_draft_prompt import (
    ImproveDraftPromptUseCase,
)
from docflow_agent.infrastructure.drafts.template_catalog import (
    DraftTemplateCatalog,
)
from docflow_agent.schemas.drafts.draft_prompt_improve_request import (
    DraftPromptImproveRequest,
)
from docflow_agent.schemas.drafts.draft_type import DraftType


class FakeLoader:
    async def load(self, data: bytes, *, source_file: str | None = None) -> Any:
        raise AssertionError("PDF loader не должен вызываться для TXT")


class FakeClient:
    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        return {"prompt": "Подготовить проект постановления о субсидиях."}


@pytest.mark.asyncio
async def test_txt_example_strips_bom() -> None:
    use_case = ExtractDraftExampleUseCase(FakeLoader())  # type: ignore[arg-type]

    result = await use_case.execute(
        "\ufeffПостановление о субсидиях".encode(),
        "example.txt",
    )

    assert result.filename == "example.txt"
    assert result.text == "Постановление о субсидиях"
    assert result.chars == len(result.text)


@pytest.mark.asyncio
async def test_unsupported_example_format() -> None:
    use_case = ExtractDraftExampleUseCase(FakeLoader())  # type: ignore[arg-type]

    with pytest.raises(UnsupportedDocumentFormat):
        await use_case.execute(b"data", "example.xlsx")


@pytest.mark.asyncio
async def test_improve_prompt_returns_llm_text() -> None:
    use_case = ImproveDraftPromptUseCase(
        FakeClient(),  # type: ignore[arg-type]
        DraftTemplateCatalog(),
        Settings(llm_enabled=True, llm_api_key="test"),
    )

    result = await use_case.execute(
        DraftPromptImproveRequest(
            document_type=DraftType.GOVERNMENT_RESOLUTION,
            prompt="Сделать постановление о субсидиях на воду",
        )
    )

    assert "постановления" in result.prompt
