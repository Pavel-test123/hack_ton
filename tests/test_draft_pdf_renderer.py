from pathlib import Path

import pymupdf
import pytest

from docflow_agent.core.config import Settings
from docflow_agent.core.exceptions.draft_render_error import DraftRenderError
from docflow_agent.domain.drafts.line_end_guard import LineEndGuard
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


def test_pdf_renders_subclause_number_with_dot(tmp_path: Path) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О взаимодействии с территориальными органами",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить порядок взаимодействия.",
                    "subclauses": [
                        {
                            "id": "sub-1",
                            "number": "1.1",
                            "text": "взаимодействие с территориальными органами",
                        }
                    ],
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)
    output = tmp_path / "draft-subclause.pdf"

    DraftPdfRenderer(Settings(draft_font_path=font), catalog).render(document, output)

    text = pymupdf.open(output)[0].get_text()
    flat = " ".join(text.split())
    assert "1.1. взаимодействие с территориальными органами" in flat
    assert "1.1)" not in flat


def test_pdf_subclause_uses_first_line_indent(tmp_path: Path) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О взаимодействии с территориальными органами",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить порядок взаимодействия.",
                    "subclauses": [
                        {
                            "id": "sub-1",
                            "number": "1.1",
                            "text": (
                                "взаимодействие с территориальными органами "
                                "исполнительной власти по вопросам обмена "
                                "информацией и совместной подготовки документов"
                            ),
                        }
                    ],
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)
    output = tmp_path / "draft-subclause-indent.pdf"

    DraftPdfRenderer(Settings(draft_font_path=font), catalog).render(document, output)

    pdf = pymupdf.open(output)
    lines: list[tuple[float, str]] = []
    try:
        for page in pdf:
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(span["text"] for span in line["spans"])
                    if text.strip():
                        lines.append((line["bbox"][0], text))
    finally:
        pdf.close()

    subclause_index = next(
        index for index, (_, text) in enumerate(lines) if text.startswith("1.1.")
    )
    first_x = lines[subclause_index][0]
    continuation_x = lines[subclause_index + 1][0]
    assert first_x > continuation_x


def test_pdf_header_contains_date_number_and_place(tmp_path: Path) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О мерах поддержки семей",
            "document_date": "04.12.2026",
            "registration_number": "123-п",
            "place": "Калининград",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить порядок предоставления мер поддержки.",
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)
    output = tmp_path / "draft-header.pdf"

    DraftPdfRenderer(Settings(draft_font_path=font), catalog).render(document, output)

    text = pymupdf.open(output)[0].get_text()
    flat = " ".join(text.split())
    assert "от 04.12.2026 № 123-п" in flat
    assert "Калининград, 2026" in flat


def test_pdf_does_not_duplicate_operative_formula(tmp_path: Path) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О порядке предоставления субсидий",
            "preamble": (
                "В соответствии с Бюджетным кодексом Российской Федерации "
                "Правительство Калининградской области устанавливает следующее."
            ),
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить порядок предоставления субсидий.",
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)
    output = tmp_path / "draft-preamble.pdf"

    DraftPdfRenderer(Settings(draft_font_path=font), catalog).render(document, output)

    text = pymupdf.open(output)[0].get_text()
    flat = " ".join(text.split())
    assert flat.count("постановляет:") == 1
    assert "устанавливает следующее" not in flat
    assert flat.count("Правительство Калининградской области постановляет:") == 1


def test_pdf_cites_legal_bases_in_preamble(tmp_path: Path) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О порядке обработки персональных данных",
            "preamble": "В целях обеспечения прав граждан",
            "legal_bases": [
                {
                    "kind": "Федеральный закон",
                    "number": "152-ФЗ",
                    "date": "2006-07-27",
                    "title": "О персональных данных",
                    "source_url": "https://publication.pravo.gov.ru/",
                }
            ],
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить порядок обработки персональных данных.",
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)
    output = tmp_path / "draft-legal-bases.pdf"

    DraftPdfRenderer(Settings(draft_font_path=font), catalog).render(document, output)

    text = pymupdf.open(output)[0].get_text()
    flat = " ".join(text.split())
    assert (
        "В соответствии с Федеральным законом от 27.07.2006 "
        "№ 152-ФЗ «О персональных данных»"
    ) in flat
    assert "В целях обеспечения прав граждан" in flat


def test_pdf_lines_do_not_end_with_preposition_or_dash(
    tmp_path: Path,
) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О порядке осуществления закупок",
            "preamble": "В соответствии с законодательством.",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": " ".join(
                        ["длинноеслово в длинноеслово и длинноеслово —"] * 10
                    )
                    + " установленном порядке.",
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)
    output = tmp_path / "draft-line-endings.pdf"

    DraftPdfRenderer(Settings(draft_font_path=font), catalog).render(
        document,
        output,
    )

    pdf = pymupdf.open(output)
    lines: list[str] = []
    try:
        for page in pdf:
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    lines.append(
                        "".join(span["text"] for span in line["spans"])
                    )
    finally:
        pdf.close()

    assert LineEndGuard().forbidden_lines(lines) == []


def test_pdf_rejects_forbidden_line_ending(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О порядке осуществления закупок",
            "preamble": "В соответствии с законодательством.",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": " ".join(["длинноеслово в"] * 4)
                    + " установленном порядке.",
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)
    renderer = DraftPdfRenderer(Settings(draft_font_path=font), catalog)
    monkeypatch.setattr(
        renderer._line_end,
        "protect",
        lambda text: text,
    )

    with pytest.raises(DraftRenderError):
        renderer.render(document, tmp_path / "draft-forbidden.pdf")


def test_pdf_rejects_paragraph_ending_with_preposition(
    tmp_path: Path,
) -> None:
    font = _find_font()
    if font is None:
        pytest.skip("Нет TTF-шрифта с кириллицей")

    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О порядке осуществления закупок",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Контроль возложить на",
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)

    with pytest.raises(DraftRenderError):
        DraftPdfRenderer(Settings(draft_font_path=font), catalog).render(
            document,
            tmp_path / "draft-forbidden-paragraph.pdf",
        )
