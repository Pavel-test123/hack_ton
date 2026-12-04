from pathlib import Path

from docx import Document as ReadDocument

from docflow_agent.infrastructure.drafts.docx_renderer import DraftDocxRenderer
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_document import DraftDocument
from docflow_agent.schemas.drafts.draft_type import DraftType


def _document(overrides: dict) -> DraftDocument:
    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(overrides)
    return DraftDocument.model_validate(template)


def _text(path: Path) -> str:
    document = ReadDocument(path)
    parts = [paragraph.text for paragraph in document.paragraphs]
    for section in document.sections:
        parts.extend(paragraph.text for paragraph in section.footer.paragraphs)
    for table in document.tables:
        for row in table.rows:
            parts.extend(cell.text for cell in row.cells)
    return "\n".join(parts)


def test_docx_contains_document_text(tmp_path: Path) -> None:
    document = _document(
        {
            "title": "О внесении изменений в порядок предоставления субсидий",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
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
    output = tmp_path / "draft.docx"

    DraftDocxRenderer(DraftTemplateCatalog()).render(document, output)

    assert output.exists()
    assert output.stat().st_size > 1000
    text = _text(output)
    assert "О внесении изменений" in text
    assert "1. Утвердить прилагаемые изменения." in text
    assert "И.И. Иванов" in text
    assert "Исполнитель" in text


def test_docx_marks_revision_needed(tmp_path: Path) -> None:
    document = _document(
        {
            "title": "О внесении изменений",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить изменения.",
                }
            ],
        }
    )
    output = tmp_path / "draft-revision.docx"

    DraftDocxRenderer(DraftTemplateCatalog()).render(
        document,
        output,
        requires_revision=True,
    )

    text = _text(output)
    assert "ТРЕБУЕТ ДОРАБОТКИ" in text
    assert "ЧЕРНОВИК" in text


def test_docx_renders_header_and_subclause(tmp_path: Path) -> None:
    document = _document(
        {
            "title": "О взаимодействии с территориальными органами",
            "document_date": "04.12.2026",
            "registration_number": "123-п",
            "place": "Калининград",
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
    output = tmp_path / "draft-header.docx"

    DraftDocxRenderer(DraftTemplateCatalog()).render(document, output)

    text = _text(output)
    assert "от 04.12.2026 № 123-п" in text
    assert "Калининград, 2026" in text
    assert "1.1. взаимодействие с территориальными органами" in text
    assert "1.1)" not in text
