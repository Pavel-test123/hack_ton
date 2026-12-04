from pathlib import Path

import pymupdf
import pytest

from docflow_agent.core.config import Settings
from docflow_agent.infrastructure.drafts.pdf_renderer import DraftPdfRenderer
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_document import DraftDocument
from docflow_agent.schemas.drafts.draft_type import DraftType

_FONT_CANDIDATES = (
    "C:/Windows/Fonts/times.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
)


def _find_font() -> str | None:
    for candidate in _FONT_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    return None


def test_pdf_contains_document_text(tmp_path: Path) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О внесении изменений в порядок предоставления субсидий",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "kind": "other",
                    "text": "Утвердить прилагаемые изменения.",
                }
            ],
            "signature_block": {
                "position": "Губернатор Калининградской области",
                "name": "И.И. Иванов",
            },
            "executor": {
                "full_name": "Петров Пётр Петрович",
                "phone": "+7 4012 00-00-00",
            },
        }
    )
    document = DraftDocument.model_validate(template)
    output = tmp_path / "draft.pdf"

    DraftPdfRenderer(Settings(draft_font_path=font), catalog).render(document, output)

    assert output.exists()
    assert output.stat().st_size > 1000
    text = pymupdf.open(output)[0].get_text()
    assert "О внесении изменений" in text
    assert "Исполнитель" in text


def test_pdf_marks_revision_needed(tmp_path: Path) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О внесении изменений в порядок предоставления субсидий",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить прилагаемые изменения.",
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)
    output = tmp_path / "draft-revision.pdf"

    DraftPdfRenderer(Settings(draft_font_path=font), catalog).render(
        document,
        output,
        requires_revision=True,
    )

    text = pymupdf.open(output)[0].get_text()
    assert "ТРЕБУЕТ ДОРАБОТКИ" in text
    assert "ЧЕРНОВИК" in text
