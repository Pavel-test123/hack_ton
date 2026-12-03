import docflow_agent.infrastructure.parsing.pdf_act_loader as loader_module
from docflow_agent.core.config import Settings
from docflow_agent.domain.review.document_type_classifier import (
    DocumentTypeClassifier,
)
from docflow_agent.domain.review.parse_quality_assessor import ParseQualityAssessor
from docflow_agent.domain.review.parse_quality_gate import ParseQualityGate
from docflow_agent.infrastructure.parsing.act_normalizer import ActDocumentNormalizer
from docflow_agent.infrastructure.parsing.pdf_act_loader import PdfActLoader
from docflow_agent.schemas.drafts.draft_type import DraftType
from docflow_agent.schemas.review.parse_quality_mode import ParseQualityMode
from docflow_agent.schemas.review.parse_quality_status import ParseQualityStatus

_TEXT_PAGE = "\n".join(
    [
        "ПРАВИТЕЛЬСТВО КАЛИНИНГРАДСКОЙ ОБЛАСТИ",
        "ПОСТАНОВЛЕНИЕ",
        "от 16 февраля 2017 г. № 61",
        "Калининград",
        "Об установлении правил делопроизводства",
        "Правительство Калининградской области постановляет:",
        "1. Установить правила делопроизводства.",
    ]
)


def _loader(*, ocr_enabled: bool) -> PdfActLoader:
    return PdfActLoader(
        normalizer=ActDocumentNormalizer(),
        classifier=DocumentTypeClassifier(),
        assessor=ParseQualityAssessor(),
        settings=Settings(ocr_enabled=ocr_enabled),
    )


async def test_loader_uses_text_layer_without_ocr(monkeypatch) -> None:
    monkeypatch.setattr(
        loader_module,
        "extract_pdf_pages",
        lambda data: [_TEXT_PAGE],
    )

    async def _should_not_call_ocr(*args, **kwargs):
        raise AssertionError("OCR не должен вызываться для текстового PDF")

    monkeypatch.setattr(loader_module, "ocr_pdf_pages", _should_not_call_ocr)

    document = await _loader(ocr_enabled=True).load(b"pdf", source_file="act.pdf")

    assert document.document_type is DraftType.GOVERNMENT_RESOLUTION
    assert document.parse_quality.ocr_used is False
    assert document.parse_quality.status is ParseQualityStatus.OK
    assert document.metadata.source_file == "act.pdf"
    assert document.metadata.source_hash.startswith("sha256:")


async def test_loader_uses_ocr_for_scanned_page(monkeypatch) -> None:
    monkeypatch.setattr(
        loader_module,
        "extract_pdf_pages",
        lambda data: [""],
    )

    async def _ocr(*args, **kwargs):
        return [_TEXT_PAGE]

    monkeypatch.setattr(loader_module, "ocr_pdf_pages", _ocr)

    document = await _loader(ocr_enabled=True).load(b"pdf")

    assert document.parse_quality.ocr_used is True
    assert document.parse_quality.status is ParseQualityStatus.OK
    assert any("OCR" in item for item in document.parse_quality.warnings)
    assert document.document_type is DraftType.GOVERNMENT_RESOLUTION


async def test_loader_uses_ocr_for_garbled_text_layer(monkeypatch) -> None:
    monkeypatch.setattr(
        loader_module,
        "extract_pdf_pages",
        lambda data: ["?" * 100],
    )

    async def _ocr(*args, **kwargs):
        return [_TEXT_PAGE]

    monkeypatch.setattr(loader_module, "ocr_pdf_pages", _ocr)

    document = await _loader(ocr_enabled=True).load(b"pdf")

    assert document.parse_quality.ocr_used is True
    assert document.document_type is DraftType.GOVERNMENT_RESOLUTION


async def test_loader_blocks_when_ocr_fails(monkeypatch) -> None:
    monkeypatch.setattr(
        loader_module,
        "extract_pdf_pages",
        lambda data: [""],
    )

    async def _ocr(*args, **kwargs):
        return []

    monkeypatch.setattr(loader_module, "ocr_pdf_pages", _ocr)

    document = await _loader(ocr_enabled=True).load(b"pdf")
    decision = ParseQualityGate().decide(document.parse_quality)

    assert document.parse_quality.status is ParseQualityStatus.FAILED
    assert decision.allowed is False
    assert decision.mode is ParseQualityMode.BLOCKED
    assert any("OCR" in item for item in document.parse_quality.warnings)


async def test_loader_skips_ocr_when_disabled(monkeypatch) -> None:
    monkeypatch.setattr(
        loader_module,
        "extract_pdf_pages",
        lambda data: [""],
    )

    async def _should_not_call_ocr(*args, **kwargs):
        raise AssertionError("OCR выключен в настройках")

    monkeypatch.setattr(loader_module, "ocr_pdf_pages", _should_not_call_ocr)

    document = await _loader(ocr_enabled=False).load(b"pdf")

    assert document.parse_quality.status is ParseQualityStatus.FAILED
    assert document.parse_quality.ocr_used is False
