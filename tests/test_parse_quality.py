from docflow_agent.domain.review.parse_quality_assessor import ParseQualityAssessor
from docflow_agent.domain.review.parse_quality_gate import ParseQualityGate
from docflow_agent.schemas.review.parse_quality_mode import ParseQualityMode
from docflow_agent.schemas.review.parse_quality_status import ParseQualityStatus


def test_full_text_is_ok() -> None:
    quality = ParseQualityAssessor().assess(["Текст " * 20] * 3)

    assert quality.status is ParseQualityStatus.OK
    assert quality.text_coverage == 1.0
    assert quality.pages_with_text == 3
    assert quality.ocr_used is False


def test_partial_text_is_limited() -> None:
    quality = ParseQualityAssessor().assess(["Текст " * 20, "", "Текст " * 20, ""])

    assert quality.status is ParseQualityStatus.PARTIAL
    assert quality.text_coverage == 0.5
    assert any("только с 2 из 4" in item for item in quality.warnings)
    assert ParseQualityGate().decide(quality).mode is ParseQualityMode.LIMITED


def test_empty_text_is_blocked() -> None:
    quality = ParseQualityAssessor().assess(["", ""])

    assert quality.status is ParseQualityStatus.FAILED
    assert quality.text_coverage == 0.0
    decision = ParseQualityGate().decide(quality)
    assert decision.allowed is False
    assert decision.mode is ParseQualityMode.BLOCKED
    assert decision.reasons


def test_garbled_text_is_not_considered_readable() -> None:
    quality = ParseQualityAssessor().assess(["?" * 100])

    assert quality.status is ParseQualityStatus.FAILED
    assert quality.pages_with_text == 0


def test_ocr_warning_is_recorded() -> None:
    quality = ParseQualityAssessor().assess(
        ["Текст " * 20],
        ocr_used=True,
        engine="ocr",
    )

    assert quality.ocr_used is True
    assert quality.engine == "ocr"
    assert any("OCR" in item for item in quality.warnings)
    assert ParseQualityGate().decide(quality).mode is ParseQualityMode.FULL
