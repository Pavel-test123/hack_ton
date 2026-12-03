import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from docflow_agent.schemas.drafts.draft_type import DraftType
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.parse_quality_status import ParseQualityStatus


def _payload() -> dict:
    return {
        "document_type": "government_resolution",
        "type_confidence": 0.97,
        "type_evidence": ["ПОСТАНОВЛЕНИЕ", "Правительство Калининградской области"],
        "metadata": {
            "issuer": "Правительство Калининградской области",
            "printed_kind": "ПОСТАНОВЛЕНИЕ",
            "document_date": "16 февраля 2017 г.",
            "registration_number": "61",
            "place": "Калининград",
            "title": "Об установлении правил делопроизводства",
            "source_file": "3900201702210004.pdf",
            "source_hash": "sha256:example",
        },
        "units": [
            {
                "id": "unit-1",
                "kind": "header",
                "text": "ПРАВИТЕЛЬСТВО КАЛИНИНГРАДСКОЙ ОБЛАСТИ",
                "page_from": 1,
                "path": "/header",
            },
            {
                "id": "unit-2",
                "kind": "clause",
                "number": "1",
                "text": "Установить правила делопроизводства.",
                "page_from": 1,
                "parent_id": "unit-1",
                "path": "/clauses/0",
                "confidence": 0.93,
                "bbox": (10.0, 20.0, 300.0, 40.0),
            },
        ],
        "tables": [
            {
                "id": "table-1",
                "unit_id": "unit-2",
                "caption": "Сроки исполнения",
                "page": 1,
                "headers": ["Поручение", "Срок"],
                "rows": [["Подготовить проект", "30 дней"]],
            }
        ],
        "attachments": [
            {
                "id": "attachment-1",
                "kind": "приложение",
                "title": "Правила делопроизводства",
                "page_from": 2,
                "referenced_by_unit_ids": ["unit-2"],
            }
        ],
        "parse_quality": {
            "status": "partial",
            "ocr_used": True,
            "engine": "tesseract",
            "pages_total": 11,
            "pages_with_text": 9,
            "text_coverage": 0.82,
            "low_confidence_units": 3,
            "warnings": ["На странице 4 низкая уверенность OCR"],
        },
    }


def test_act_document_accepts_normalized_payload() -> None:
    document = ActDocument.model_validate(_payload())

    assert document.document_type is DraftType.GOVERNMENT_RESOLUTION
    assert document.type_confidence == 0.97
    assert document.units[0].kind is ActUnitKind.HEADER
    assert document.units[1].bbox == (10.0, 20.0, 300.0, 40.0)
    assert document.parse_quality.status is ParseQualityStatus.PARTIAL
    assert document.parse_quality.ocr_used is True
    assert document.attachments[0].referenced_by_unit_ids == ["unit-2"]


def test_act_document_serializes_to_json() -> None:
    document = ActDocument.model_validate(_payload())
    payload = json.loads(document.model_dump_json())

    assert payload["document_type"] == "government_resolution"
    assert payload["units"][1]["kind"] == "clause"
    assert payload["parse_quality"]["status"] == "partial"


def test_act_document_allows_unknown_type() -> None:
    document = ActDocument(parse_quality={"status": "failed"})

    assert document.document_type is None
    assert document.type_confidence == 0.0
    assert document.parse_quality.status is ParseQualityStatus.FAILED


def test_act_document_rejects_invalid_confidence() -> None:
    with pytest.raises(ValidationError):
        ActDocument(type_confidence=1.5)


def test_act_document_rejects_empty_unit_id() -> None:
    with pytest.raises(ValidationError):
        ActDocument(units=[{"id": "", "text": "Пункт 1"}])


def _fixture(name: str) -> Path:
    return Path(__file__).parent / "fixtures" / "review" / name


def test_clean_fixture_is_valid() -> None:
    document = ActDocument.model_validate_json(
        _fixture("act_document_clean.json").read_text(encoding="utf-8")
    )

    assert document.document_type is DraftType.GOVERNMENT_RESOLUTION
    assert document.metadata.registration_number == "61"
    assert document.attachments[0].referenced_by_unit_ids == ["u-clause-1"]
    assert document.parse_quality.status is ParseQualityStatus.OK


def test_contradiction_fixture_keeps_evidence_anchors() -> None:
    document = ActDocument.model_validate_json(
        _fixture("act_document_contradiction.json").read_text(encoding="utf-8")
    )

    deadlines = [
        unit
        for unit in document.units
        if "Отчёт предоставляется" in unit.text
    ]
    assert len(deadlines) == 2
    assert {unit.number for unit in deadlines} == {"3", "7"}
    assert all(unit.path for unit in deadlines)


def test_bad_ocr_fixture_is_marked_as_failed() -> None:
    document = ActDocument.model_validate_json(
        _fixture("act_document_bad_ocr.json").read_text(encoding="utf-8")
    )

    assert document.document_type is None
    assert document.parse_quality.status is ParseQualityStatus.FAILED
    assert document.parse_quality.text_coverage == 0.21
    assert document.parse_quality.warnings
