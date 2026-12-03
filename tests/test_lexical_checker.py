from pathlib import Path

from docflow_agent.domain.review.lexical_checker import LexicalChecker
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.finding_severity import FindingSeverity


def _fixture(name: str) -> ActDocument:
    path = Path(__file__).parent / "fixtures" / "review" / name
    return ActDocument.model_validate_json(path.read_text(encoding="utf-8"))


def _text_fixture(name: str) -> ActDocument:
    document = _fixture(name)
    document.parse_quality.ocr_used = False
    return document


def _clause(document: ActDocument, number: str):
    return next(
        unit
        for unit in document.units
        if unit.kind is ActUnitKind.CLAUSE and unit.number == number
    )


def _codes(document: ActDocument) -> set[str]:
    return {finding.type for finding in LexicalChecker().check(document)}


def test_clean_fixture_has_no_lexical_findings() -> None:
    assert LexicalChecker().check(_fixture("act_document_clean.json")) == []


def test_typo_is_fixable() -> None:
    document = _text_fixture("act_document_clean.json")
    _clause(document, "1").text = "Организщия делопроизводства возложена на службу."

    findings = LexicalChecker().check(document)
    finding = next(item for item in findings if item.type == "TYPO_SUSPECTED")

    assert finding.severity is FindingSeverity.MINOR
    assert finding.auto_fixable is True
    assert "организация" in (finding.recommendation or "")


def test_grammar_rule() -> None:
    document = _text_fixture("act_document_clean.json")
    _clause(document, "1").text = "В соответствие с пунктом 2 установить порядок."

    assert "GRAMMAR_SUSPECTED" in _codes(document)


def test_vague_style_rule() -> None:
    document = _text_fixture("act_document_clean.json")
    _clause(document, "1").text = "Утвердить перечень документов, справок и т.д."

    assert "STYLE_VAGUE" in _codes(document)


def test_ocr_artifact_is_info_not_document_error() -> None:
    document = _fixture("act_document_clean.json")
    _clause(document, "1").text = "ПРАВИТЕЛЬСТВО КАЈШНИНГРАДСКОЙ ОБЛАСТИ N2 61"

    findings = LexicalChecker().check(document)
    finding = next(item for item in findings if item.type == "OCR_ARTIFACT")

    assert finding.severity is FindingSeverity.INFO
    assert "OCR" in finding.title


def test_unbalanced_quotes() -> None:
    document = _text_fixture("act_document_clean.json")
    title = next(
        unit for unit in document.units if unit.kind is ActUnitKind.TITLE
    )
    title.text = "«Правила делопроизводства"

    assert "QUOTES_UNBALANCED" in _codes(document)


def test_terminology_inconsistency() -> None:
    document = _text_fixture("act_document_clean.json")
    _clause(document, "1").text = "Орган исполнительной власти утверждает правила."
    _clause(document, "2").text = "Исполнительный орган обеспечивает исполнение."

    assert "TERMINOLOGY_INCONSISTENT" in _codes(document)


def test_abbreviation_without_definition() -> None:
    document = _text_fixture("act_document_clean.json")
    _clause(document, "1").text = "РФ устанавливает требования к документу."

    assert "ABBREVIATION_WITHOUT_DEFINITION" in _codes(document)


def test_no_duplicate_findings_per_unit() -> None:
    document = _text_fixture("act_document_clean.json")
    _clause(document, "1").text = "Организщия и ещё раз организщия."

    findings = [
        item
        for item in LexicalChecker().check(document)
        if item.type == "TYPO_SUSPECTED"
    ]

    assert len(findings) == 1


def test_ocr_mode_marks_lexical_noise_as_artifact() -> None:
    document = _fixture("act_document_clean.json")
    document.parse_quality.ocr_used = True
    _clause(document, "1").text = "Организщия (без закрывающей скобки"

    findings = LexicalChecker().check(document)

    assert any(item.type == "OCR_ARTIFACT" for item in findings)
    assert not any(item.type == "TYPO_SUSPECTED" for item in findings)
    assert not any(item.type == "PARENTHESES_UNBALANCED" for item in findings)
