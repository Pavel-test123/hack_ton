from docx import Document as DocxDocument

from docflow_agent.infrastructure.review.fixed_document_builder import (
    FixedDocumentBuilder,
)
from docflow_agent.schemas.review.fix_item import FixItem


def _paragraphs(data: bytes) -> list[str]:
    import io

    document = DocxDocument(io.BytesIO(data))
    return [paragraph.text for paragraph in document.paragraphs]


def test_builder_applies_suggested_text_and_writes_journal() -> None:
    item = FixItem(
        id="FIX-001",
        title="Единый срок отчётности",
        target="/clauses/2",
        original="Отчёт предоставляется ежеквартально.",
        suggested="Отчёт предоставляется ежемесячно.",
        explanation="В документе два разных срока.",
        requires_legal_review=True,
    )

    data, applied = FixedDocumentBuilder().build(
        "Преамбула.\nОтчёт предоставляется ежеквартально.\nКонец.",
        source_file="act.pdf",
        items=[item],
    )

    paragraphs = _paragraphs(data)
    assert applied == 1
    assert "Отчёт предоставляется ежемесячно." in paragraphs
    assert "Отчёт предоставляется ежеквартально." not in paragraphs
    assert "Журнал правок" in paragraphs
    assert "Требуется проверка юриста." in paragraphs
    assert data.startswith(b"PK")


def test_builder_ignores_pending_manual_fixes() -> None:
    item = FixItem(
        id="FIX-001",
        title="Нужна ручная правка",
        original="Срок до 10 числа.",
        suggested=None,
        requires_legal_review=True,
    )

    data, applied = FixedDocumentBuilder().build(
        "Срок до 10 числа.",
        source_file="act.pdf",
        items=[item],
    )

    paragraphs = _paragraphs(data)
    assert applied == 0
    assert "Срок до 10 числа." in paragraphs
    assert "Предлагается: требуется ручная правка." in paragraphs
