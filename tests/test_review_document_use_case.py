from pathlib import Path

import pytest

from docflow_agent.domain.analysis.text_summarizer import TextSummarizer
from docflow_agent.domain.review.act_registry import ActRegistry
from docflow_agent.domain.review.claim_extractor import ClaimExtractor
from docflow_agent.domain.review.contradiction_candidate_generator import (
    ContradictionCandidateGenerator,
)
from docflow_agent.domain.review.heuristic_contradiction_judge import (
    HeuristicContradictionJudge,
)
from docflow_agent.domain.review.heuristic_external_conflict_judge import (
    HeuristicExternalConflictJudge,
)
from docflow_agent.domain.review.lexical_checker import LexicalChecker
from docflow_agent.domain.review.norm_retriever import NormRetriever
from docflow_agent.domain.review.parse_quality_gate import ParseQualityGate
from docflow_agent.domain.review.recommendation_builder import RecommendationBuilder
from docflow_agent.domain.review.reference_checker import ReferenceChecker
from docflow_agent.domain.review.reference_extractor import ReferenceExtractor
from docflow_agent.domain.review.reference_info_builder import ReferenceInfoBuilder
from docflow_agent.domain.review.requirements_checker import RequirementsChecker
from docflow_agent.domain.review.review_scorer import ReviewScorer
from docflow_agent.domain.review.review_summary_builder import ReviewSummaryBuilder
from docflow_agent.domain.review.structure_checker import StructureChecker
from docflow_agent.domain.use_cases.detect_contradictions import (
    DetectContradictionsUseCase,
)
from docflow_agent.domain.use_cases.detect_external_conflicts import (
    DetectExternalConflictsUseCase,
)
from docflow_agent.domain.use_cases.review_document import ReviewDocumentUseCase
from docflow_agent.infrastructure.rules.act_registry_catalog import (
    ActRegistryCatalog,
)
from docflow_agent.infrastructure.rules.norm_corpus_catalog import (
    NormCorpusCatalog,
)
from docflow_agent.infrastructure.rules.requirements_catalog import (
    RequirementsCatalog,
)
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.parse_quality_status import ParseQualityStatus
from docflow_agent.schemas.review.reference_info import ReferenceInfo
from docflow_agent.schemas.review.review_status import ReviewStatus


class _FakeReferenceReviewer:
    async def execute(self, document: ActDocument):
        return (
            [
                ReferenceInfo(
                    id="REF-001",
                    act_type="Федеральный закон",
                    number="149-ФЗ",
                    date_text="27 июля 2006 года",
                    title="Об информации",
                    found_in_registry=True,
                    official_url=(
                        "https://publication.pravo.gov.ru/document/0001200607270014"
                    ),
                    official_url_kind="publication",
                    source="publication.pravo.gov.ru",
                    quote="Федеральный закон от 27 июля 2006 года № 149-ФЗ",
                )
            ],
            [],
        )


class _PassthroughRecommendationWriter:
    async def rewrite(self, recommendations, findings):
        return recommendations


class _FakeLocalReviewer:
    async def execute(self, document, references):
        return references, [], []


class _FakeLoader:
    def __init__(self, document: ActDocument) -> None:
        self._document = document

    async def load(self, data: bytes, *, source_file: str | None = None):
        return self._document


def _fixture(name: str) -> ActDocument:
    path = Path(__file__).parent / "fixtures" / "review" / name
    return ActDocument.model_validate_json(path.read_text(encoding="utf-8"))


def _use_case(document: ActDocument) -> ReviewDocumentUseCase:
    registry = ActRegistry(ActRegistryCatalog().load().acts)
    return ReviewDocumentUseCase(
        loader=_FakeLoader(document),
        gate=ParseQualityGate(),
        structure=StructureChecker(),
        requirements=RequirementsChecker(),
        requirements_catalog=RequirementsCatalog().load(),
        lexical=LexicalChecker(),
        contradictions=DetectContradictionsUseCase(
            ClaimExtractor(),
            ContradictionCandidateGenerator(),
            HeuristicContradictionJudge(),
            HeuristicContradictionJudge(),
        ),
        reference_extractor=ReferenceExtractor(),
        reference_checker=ReferenceChecker(registry),
        reference_info_builder=ReferenceInfoBuilder(registry),
        external=DetectExternalConflictsUseCase(
            ClaimExtractor(),
            NormRetriever(),
            HeuristicExternalConflictJudge(),
            HeuristicExternalConflictJudge(),
        ),
        norm_corpus=NormCorpusCatalog().load(),
        scorer=ReviewScorer(),
        recommendations=RecommendationBuilder(),
        reference_reviewer=_FakeReferenceReviewer(),
        recommendation_writer=_PassthroughRecommendationWriter(),
        summary_builder=ReviewSummaryBuilder(
            TextSummarizer(max_sentences=3, max_chars=600)
        ),
        local_reviewer=_FakeLocalReviewer(),
    )


@pytest.mark.asyncio
async def test_clean_document_is_ready_for_review() -> None:
    report = await _use_case(_fixture("act_document_clean.json")).execute(b"pdf")

    assert report.status is ReviewStatus.READY_FOR_REVIEW
    assert report.scores.overall == 100
    assert report.counts.total >= 1
    assert report.coverage.external_checked is True
    assert report.references
    assert report.references[0].official_url.startswith(
        "https://publication.pravo.gov.ru/"
    )
    assert report.recommendations == []
    assert report.document_summary.short_summary
    assert {
        section.key for section in report.document_summary.sections
    } == {
        "about",
        "essence",
        "affected",
        "terms_and_amounts",
        "attention",
    }
    assert "## О документе" in report.document_summary.detailed_summary


@pytest.mark.asyncio
async def test_use_case_emits_progress() -> None:
    events = []

    async def progress(event) -> None:
        events.append(event)

    await _use_case(_fixture("act_document_clean.json")).execute(
        b"pdf",
        progress=progress,
    )

    stages = {event.stage for event in events}
    assert {
        "start",
        "parsed",
        "structure",
        "requirements",
        "lexical",
        "internal_contradictions",
        "references",
        "local_documents",
        "external_semantic",
        "scoring",
        "summary",
    } <= stages
    assert all(0 <= event.percent <= 100 for event in events)


@pytest.mark.asyncio
async def test_contradiction_document_is_blocked() -> None:
    report = await _use_case(
        _fixture("act_document_contradiction.json")
    ).execute(b"pdf")

    assert report.status is ReviewStatus.BLOCKED
    assert report.counts.critical >= 1
    assert report.recommendations
    assert any(
        finding.category.value == "internal_contradiction"
        for finding in report.findings
    )


@pytest.mark.asyncio
async def test_bad_ocr_returns_blocked_report_without_checks() -> None:
    report = await _use_case(_fixture("act_document_bad_ocr.json")).execute(b"pdf")

    assert report.status is ReviewStatus.BLOCKED
    assert report.scores.overall == 0
    assert report.counts.total == 1
    assert report.findings[0].type == "PARSE_QUALITY_BLOCKED"
    assert report.coverage.external_checked is False


@pytest.mark.asyncio
async def test_limited_quality_caps_score_and_status() -> None:
    document = _fixture("act_document_clean.json")
    document.parse_quality.status = ParseQualityStatus.PARTIAL
    document.parse_quality.text_coverage = 0.5

    report = await _use_case(document).execute(b"pdf")

    assert report.status is ReviewStatus.NEEDS_WORK
    assert report.scores.overall <= 70
    assert any(
        finding.type == "PARSE_QUALITY_LIMITED"
        for finding in report.findings
    )
