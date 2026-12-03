from pathlib import Path

from docflow_agent.domain.review.structure_checker import StructureChecker
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_unit import ActUnit
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.finding_severity import FindingSeverity


def _fixture(name: str) -> ActDocument:
    path = Path(__file__).parent / "fixtures" / "review" / name
    return ActDocument.model_validate_json(path.read_text(encoding="utf-8"))


def _codes(document: ActDocument) -> set[str]:
    return {finding.type for finding in StructureChecker().check(document)}


def test_clean_fixture_has_only_executor_info() -> None:
    document = _fixture("act_document_clean.json")

    findings = StructureChecker().check(document)

    assert {finding.type for finding in findings} == {"EXECUTOR_NOT_FOUND"}
    assert findings[0].severity is FindingSeverity.INFO


def test_contradiction_fixture_flags_number_gap_and_signature() -> None:
    document = _fixture("act_document_contradiction.json")

    codes = _codes(document)

    assert "CLAUSE_NUMBER_GAP" in codes
    assert "REGISTRATION_NUMBER_MISSING" in codes
    assert "SIGNATURE_MISSING" in codes
    assert "EXECUTOR_NOT_FOUND" in codes


def test_bad_ocr_fixture_flags_type_and_missing_metadata() -> None:
    document = _fixture("act_document_bad_ocr.json")

    codes = _codes(document)

    assert "TYPE_NOT_DETECTED" in codes
    assert "TITLE_MISSING" in codes
    assert "ISSUER_MISSING" in codes
    assert "DATE_MISSING" in codes
    assert "REGISTRATION_NUMBER_MISSING" in codes
    assert "PLACE_MISSING" in codes
    assert "CLAUSES_MISSING" in codes
    assert "SIGNATURE_MISSING" in codes


def test_missing_signature_is_info_not_major() -> None:
    document = _fixture("act_document_contradiction.json")

    findings = StructureChecker().check(document)
    finding = next(
        item for item in findings if item.type == "SIGNATURE_MISSING"
    )

    assert finding.severity is FindingSeverity.INFO
    assert finding.requires_legal_review is False


def test_title_trailing_period_is_minor() -> None:
    document = _fixture("act_document_clean.json")
    document.metadata.title = f"{document.metadata.title}."

    findings = StructureChecker().check(document)
    finding = next(item for item in findings if item.type == "TITLE_TRAILING_PERIOD")

    assert finding.severity is FindingSeverity.MINOR
    assert finding.auto_fixable is True


def test_attachment_mention_without_attachment_is_critical() -> None:
    document = _fixture("act_document_clean.json")
    document.attachments = []

    findings = StructureChecker().check(document)
    finding = next(item for item in findings if item.type == "ATTACHMENT_MISSING")

    assert finding.severity is FindingSeverity.CRITICAL
    assert finding.requirement_id == "R09"


def test_attachment_number_above_available_is_critical() -> None:
    document = _fixture("act_document_clean.json")
    document.units.append(
        ActUnit(
            id="u-clause-extra",
            kind=ActUnitKind.CLAUSE,
            number="3",
            text="Отчёт предоставляется согласно приложению 3.",
            page_from=1,
            path="/clauses/2",
        )
    )

    findings = StructureChecker().check(document)

    assert any(item.type == "ATTACHMENT_MISSING" for item in findings)


def test_kind_mismatch_is_critical() -> None:
    document = _fixture("act_document_clean.json")
    document.metadata.printed_kind = "УКАЗ"

    findings = StructureChecker().check(document)
    finding = next(item for item in findings if item.type == "KIND_MISMATCH")

    assert finding.severity is FindingSeverity.CRITICAL
    assert finding.requires_legal_review is True


def test_internal_reference_to_missing_clause() -> None:
    document = _fixture("act_document_clean.json")
    clause = next(
        unit
        for unit in document.units
        if unit.kind is ActUnitKind.CLAUSE and unit.number == "1"
    )
    clause.text = (
        "Установить правила в соответствии с пунктом 9 настоящего постановления."
    )

    findings = StructureChecker().check(document)
    finding = next(
        item for item in findings if item.type == "INTERNAL_REFERENCE_MISSING"
    )

    assert finding.severity is FindingSeverity.MAJOR
    assert "9" in finding.explanation


def test_place_mismatch() -> None:
    document = _fixture("act_document_clean.json")
    document.metadata.place = "Москва"

    findings = StructureChecker().check(document)
    finding = next(item for item in findings if item.type == "PLACE_MISMATCH")

    assert finding.severity is FindingSeverity.MAJOR


def test_duplicate_clause_number() -> None:
    document = _fixture("act_document_clean.json")
    document.units.append(
        ActUnit(
            id="u-clause-duplicate",
            kind=ActUnitKind.CLAUSE,
            number="1",
            text="Дублирующий пункт.",
            page_from=1,
            path="/clauses/2",
        )
    )

    findings = StructureChecker().check(document)

    assert any(item.type == "CLAUSE_NUMBER_DUPLICATE" for item in findings)
