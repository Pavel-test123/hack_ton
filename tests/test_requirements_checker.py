from pathlib import Path

from docflow_agent.domain.review.requirements_checker import RequirementsChecker
from docflow_agent.domain.review.structure_checker import StructureChecker
from docflow_agent.infrastructure.rules.requirements_catalog import RequirementsCatalog
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.requirement import Requirement
from docflow_agent.schemas.review.requirement_status import RequirementStatus
from docflow_agent.schemas.review.requirements_document import RequirementsDocument


def _fixture(name: str) -> ActDocument:
    path = Path(__file__).parent / "fixtures" / "review" / name
    return ActDocument.model_validate_json(path.read_text(encoding="utf-8"))


def _report(name: str):
    document = _fixture(name)
    findings = StructureChecker().check(document)
    catalog = RequirementsCatalog().load()
    return RequirementsChecker().check(document, catalog, findings)


def test_catalog_loads_all_requirements() -> None:
    catalog = RequirementsCatalog().load()

    assert catalog.version == "0.1.0"
    assert len(catalog.requirements) == 16
    assert {item.id for item in catalog.requirements} >= {
        "R01",
        "R04",
        "R08",
        "R09",
        "R16",
    }


def test_clean_fixture_passes_auto_checks() -> None:
    report = _report("act_document_clean.json")

    assert report.total == 16
    assert report.failed == 0
    assert report.passed == 7
    assert report.manual == 9
    assert report.not_applicable == 0
    assert report.unknown == 0
    assert report.checks[0].requirement_id == "R01"


def test_contradiction_fixture_fails_number_and_signature() -> None:
    report = _report("act_document_contradiction.json")
    by_id = {check.requirement_id: check for check in report.checks}

    assert by_id["R04"].status is RequirementStatus.FAILED
    assert by_id["R06"].status is RequirementStatus.FAILED
    assert by_id["R07"].status is RequirementStatus.FAILED
    assert by_id["R09"].status is RequirementStatus.NOT_APPLICABLE
    assert by_id["R08"].status is RequirementStatus.MANUAL
    assert report.failed == 3
    assert report.not_applicable == 1


def test_bad_ocr_fixture_fails_all_auto_checks() -> None:
    report = _report("act_document_bad_ocr.json")
    by_id = {check.requirement_id: check for check in report.checks}

    for requirement_id in ("R01", "R02", "R03", "R04", "R06", "R07"):
        assert by_id[requirement_id].status is RequirementStatus.FAILED
    assert report.passed == 0
    assert report.failed == 6
    assert report.manual == 9
    assert report.not_applicable == 1


def test_manual_requirements_are_not_scored_as_failures() -> None:
    report = _report("act_document_clean.json")
    by_id = {check.requirement_id: check for check in report.checks}

    assert by_id["R05"].status is RequirementStatus.MANUAL
    assert by_id["R10"].status is RequirementStatus.MANUAL
    assert by_id["R14"].status is RequirementStatus.MANUAL
    assert by_id["R16"].status is RequirementStatus.MANUAL


def test_unknown_requirement_is_reported_explicitly() -> None:
    document = _fixture("act_document_clean.json")
    catalog = RequirementsDocument(
        version="test",
        requirements=[
            Requirement(
                id="RX-01",
                path="custom",
                level="required",
                description="Неизвестное требование",
            )
        ],
    )

    report = RequirementsChecker().check(document, catalog)

    assert report.unknown == 1
    assert report.checks[0].status is RequirementStatus.UNKNOWN
