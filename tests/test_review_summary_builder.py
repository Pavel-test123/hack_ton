from pathlib import Path

from docflow_agent.domain.analysis.text_summarizer import TextSummarizer
from docflow_agent.domain.review.review_summary_builder import ReviewSummaryBuilder
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_unit import ActUnit
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.finding_severity import FindingSeverity
from docflow_agent.schemas.review.review_finding import ReviewFinding


def _fixture(name: str) -> ActDocument:
    path = Path(__file__).parent / "fixtures" / "review" / name
    return ActDocument.model_validate_json(path.read_text(encoding="utf-8"))


def _builder() -> ReviewSummaryBuilder:
    return ReviewSummaryBuilder(
        TextSummarizer(max_sentences=3, max_chars=600)
    )


def test_summary_uses_parser_section_template() -> None:
    summary = _builder().build(_fixture("act_document_clean.json"), [])

    assert [section.key for section in summary.sections] == [
        "about",
        "essence",
        "affected",
        "terms_and_amounts",
        "attention",
    ]
    assert [section.title for section in summary.sections] == [
        "О документе",
        "Суть",
        "Кого касается",
        "Сроки и суммы",
        "На что обратить внимание",
    ]
    assert "Правительство Калининградской области" in summary.sections[0].text
    assert "## О документе" in summary.detailed_summary
    assert "## На что обратить внимание" in summary.detailed_summary
    assert summary.short_summary
    assert len(summary.short_summary) <= 300
    assert summary.method == "heuristic"


def test_summary_attention_includes_findings() -> None:
    finding = ReviewFinding(
        id="F-001",
        type="deadline_conflict",
        severity=FindingSeverity.CRITICAL,
        title="Разные сроки отчётности",
    )

    summary = _builder().build(_fixture("act_document_clean.json"), [finding])

    attention = next(
        section for section in summary.sections if section.key == "attention"
    )
    assert "Критичных: 1" in attention.text
    assert "Разные сроки отчётности" in attention.text
    assert "критично" in attention.text


def test_summary_extracts_dates_and_amounts() -> None:
    document = ActDocument(
        metadata={"title": "О мерах поддержки"},
        units=[
            ActUnit(
                id="u-1",
                kind=ActUnitKind.CLAUSE,
                number="1",
                text=(
                    "Мера вступает в силу с 1 марта 2027 года. "
                    "Финансирование составит 1500000 рублей. "
                    "Отчёт предоставляется в течение 30 дней."
                ),
                path="/clauses/0",
            )
        ],
    )

    summary = _builder().build(document, [])

    terms = next(
        section
        for section in summary.sections
        if section.key == "terms_and_amounts"
    )
    assert "1 марта 2027" in terms.text
    assert "1500000 рублей" in terms.text
    assert "в течение 30 дней" in terms.text


def test_summary_falls_back_for_empty_document() -> None:
    summary = _builder().build(ActDocument(), [])

    assert summary.sections[0].text == "Реквизиты документа не распознаны."
    assert summary.sections[1].text == "Содержание документа не распознано."
    assert summary.sections[3].text == "Сроки и суммы в тексте не указаны."
