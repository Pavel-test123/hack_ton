from typing import Any

import pytest

from docflow_agent.core.exceptions.unsupported_document_format import (
    UnsupportedDocumentFormat,
)
from docflow_agent.domain.use_cases.extract_draft_example import (
    ExtractDraftExampleUseCase,
)


class FakeLoader:
    async def load(self, data: bytes, *, source_file: str | None = None) -> Any:
        raise AssertionError("PDF loader не должен вызываться для TXT")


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
