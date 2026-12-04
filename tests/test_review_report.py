import json
from pathlib import Path

from docflow_agent.schemas.review.evidence_source import EvidenceSource
from docflow_agent.schemas.review.finding_severity import FindingSeverity
from docflow_agent.schemas.review.recommendation_priority import RecommendationPriority
from docflow_agent.schemas.review.review_category import ReviewCategory
from docflow_agent.schemas.review.review_report import ReviewReport
from docflow_agent.schemas.review.review_status import ReviewStatus


def _fixture() -> Path:
    return (
        Path(__file__).parent
        / "fixtures"
        / "review"
        / "review_report_example.json"
    )


def test_review_report_fixture_is_valid() -> None:
    report = ReviewReport.model_validate_json(
        _fixture().read_text(encoding="utf-8")
    )

    assert report.status is ReviewStatus.BLOCKED
    assert report.document.metadata.registration_number is None
    assert report.counts.critical == 1
    assert report.counts.total == len(report.findings)
    assert report.scores.consistency == 30
    assert report.coverage.external_checked is True
    assert report.coverage.corpus_acts == 16
    assert report.document_summary.short_summary
    assert [
        section.key for section in report.document_summary.sections
    ] == [
        "about",
        "essence",
        "affected",
        "terms_and_amounts",
        "attention",
    ]


def test_internal_contradiction_has_two_quotes() -> None:
    report = ReviewReport.model_validate_json(
        _fixture().read_text(encoding="utf-8")
    )
    finding = next(item for item in report.findings if item.id == "F-001")

    assert finding.category is ReviewCategory.INTERNAL_CONTRADICTION
    assert finding.severity is FindingSeverity.CRITICAL
    assert len(finding.evidence) == 2
    assert {item.unit_id for item in finding.evidence} == {"u-clause-3", "u-clause-7"}
    assert all(item.quote for item in finding.evidence)


def test_external_conflict_has_act_citation() -> None:
    report = ReviewReport.model_validate_json(
        _fixture().read_text(encoding="utf-8")
    )
    finding = next(item for item in report.findings if item.id == "F-002")
    external = next(
        item for item in finding.evidence if item.source is EvidenceSource.EXTERNAL_ACT
    )

    assert external.act_number == "149-ФЗ"
    assert external.act_article == "ст. 11, ч. 2"
    assert external.act_edition
    assert external.source_url
    assert finding.requires_legal_review is True


def test_recommendations_are_linked_to_findings() -> None:
    report = ReviewReport.model_validate_json(
        _fixture().read_text(encoding="utf-8")
    )

    finding_ids = {item.id for item in report.findings}
    recommendation_ids = {item.finding_id for item in report.recommendations}

    assert recommendation_ids <= finding_ids
    assert report.recommendations[0].priority is RecommendationPriority.BLOCKING
    assert report.recommendations[0].requires_legal_review is True


def test_review_report_round_trip() -> None:
    report = ReviewReport.model_validate_json(
        _fixture().read_text(encoding="utf-8")
    )
    payload = json.loads(report.model_dump_json())

    restored = ReviewReport.model_validate(payload)

    assert restored.review_id == report.review_id
    assert restored.status is report.status
    assert len(restored.findings) == len(report.findings)
    assert restored.findings[0].evidence[0].quote == report.findings[0].evidence[0].quote
