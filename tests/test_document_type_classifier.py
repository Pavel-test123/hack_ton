from pathlib import Path

from docflow_agent.domain.review.document_type_classifier import (
    DocumentTypeClassifier,
)
from docflow_agent.schemas.drafts.draft_type import DraftType
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_metadata import ActMetadata
from docflow_agent.schemas.review.act_unit import ActUnit
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.type_detection_status import TypeDetectionStatus


def _document(
    *,
    printed_kind: str | None = None,
    issuer: str | None = None,
    preamble: str | None = None,
    registration_number: str | None = None,
    units: list[ActUnit] | None = None,
) -> ActDocument:
    return ActDocument(
        metadata=ActMetadata(
            printed_kind=printed_kind,
            issuer=issuer,
            preamble=preamble,
            registration_number=registration_number,
        ),
        units=units or [],
    )


def test_clean_fixture_detects_government_resolution() -> None:
    path = (
        Path(__file__).parent
        / "fixtures"
        / "review"
        / "act_document_clean.json"
    )
    document = ActDocument.model_validate_json(path.read_text(encoding="utf-8"))

    result = DocumentTypeClassifier().classify(document)

    assert result.status is TypeDetectionStatus.DETECTED
    assert result.document_type is DraftType.GOVERNMENT_RESOLUTION
    assert result.confidence >= 0.8
    assert any("постановление" in item for item in result.evidence)


def test_detects_government_order_by_suffix_and_issuer() -> None:
    document = _document(
        printed_kind="РАСПОРЯЖЕНИЕ",
        issuer="Правительство Калининградской области",
        registration_number="12-рп",
    )

    result = DocumentTypeClassifier().classify(document)

    assert result.status is TypeDetectionStatus.DETECTED
    assert result.document_type is DraftType.GOVERNMENT_ORDER
    assert "суффикс номера: -рп" in result.evidence


def test_detects_governor_order_by_suffix_and_issuer() -> None:
    document = _document(
        printed_kind="РАСПОРЯЖЕНИЕ",
        issuer="Губернатор Калининградской области",
        registration_number="12-р",
    )

    result = DocumentTypeClassifier().classify(document)

    assert result.status is TypeDetectionStatus.DETECTED
    assert result.document_type is DraftType.GOVERNOR_ORDER
    assert "суффикс номера: -р" in result.evidence


def test_detects_governor_decree_by_formula() -> None:
    document = _document(
        printed_kind="УКАЗ",
        issuer="Губернатор Калининградской области",
        preamble="постановляю:",
        registration_number="12-у",
    )

    result = DocumentTypeClassifier().classify(document)

    assert result.status is TypeDetectionStatus.DETECTED
    assert result.document_type is DraftType.GOVERNOR_DECREE
    assert "формула: постановляю" in result.evidence


def test_bare_rasporyazhenie_is_ambiguous() -> None:
    document = _document(printed_kind="РАСПОРЯЖЕНИЕ")

    result = DocumentTypeClassifier().classify(document)

    assert result.status is TypeDetectionStatus.AMBIGUOUS
    assert result.document_type is None
    assert {item.document_type for item in result.candidates} == {
        DraftType.GOVERNMENT_ORDER,
        DraftType.GOVERNOR_ORDER,
    }


def test_conflicting_strong_signals_are_ambiguous() -> None:
    document = _document(
        printed_kind="УКАЗ",
        issuer="Правительство Калининградской области",
        preamble="Правительство Калининградской области постановляет:",
        registration_number="12-у",
    )

    result = DocumentTypeClassifier().classify(document)

    assert result.status is TypeDetectionStatus.AMBIGUOUS
    assert result.document_type is None
    assert result.conflicts
    assert "разные типы" in result.conflicts[0]


def test_empty_document_is_unknown() -> None:
    result = DocumentTypeClassifier().classify(_document())

    assert result.status is TypeDetectionStatus.UNKNOWN
    assert result.document_type is None
    assert result.confidence == 0.0
    assert result.candidates == []


def test_detects_type_from_header_units_without_metadata() -> None:
    document = _document(
        units=[
            ActUnit(
                id="u-header",
                kind=ActUnitKind.HEADER,
                text="ПРАВИТЕЛЬСТВО КАЛИНИНГРАДСКОЙ ОБЛАСТИ",
                path="/header",
            ),
            ActUnit(
                id="u-kind",
                kind=ActUnitKind.OTHER,
                text="ПОСТАНОВЛЕНИЕ",
                path="/kind",
            ),
            ActUnit(
                id="u-preamble",
                kind=ActUnitKind.PREAMBLE,
                text="Правительство Калининградской области постановляет:",
                path="/preamble",
            ),
        ]
    )

    result = DocumentTypeClassifier().classify(document)

    assert result.status is TypeDetectionStatus.DETECTED
    assert result.document_type is DraftType.GOVERNMENT_RESOLUTION
    assert any("вид акта" in item for item in result.evidence)
    assert any("автор" in item for item in result.evidence)
    assert any("формула" in item for item in result.evidence)
