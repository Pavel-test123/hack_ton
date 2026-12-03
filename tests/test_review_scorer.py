from docflow_agent.domain.review.recommendation_builder import RecommendationBuilder
from docflow_agent.domain.review.review_scorer import ReviewScorer
from docflow_agent.schemas.review.finding_severity import FindingSeverity
from docflow_agent.schemas.review.parse_quality_decision import ParseQualityDecision
from docflow_agent.schemas.review.parse_quality_mode import ParseQualityMode
from docflow_agent.schemas.review.recommendation_priority import RecommendationPriority
from docflow_agent.schemas.review.requirements_report import RequirementsReport
from docflow_agent.schemas.review.review_category import ReviewCategory
from docflow_agent.schemas.review.review_finding import ReviewFinding
from docflow_agent.schemas.review.review_status import ReviewStatus


def _finding(
    finding_id: str,
    *,
    category: ReviewCategory = ReviewCategory.STRUCTURE,
    severity: FindingSeverity = FindingSeverity.MAJOR,
) -> ReviewFinding:
    return ReviewFinding(
        id=finding_id,
        category=category,
        type="test",
        severity=severity,
        title="Тестовая находка",
        recommendation="Исправить тестовую находку.",
    )


def _quality(mode: ParseQualityMode) -> ParseQualityDecision:
    return ParseQualityDecision(allowed=True, mode=mode)


def test_status_gates() -> None:
    scorer = ReviewScorer()
    requirements = RequirementsReport()

    assert (
        scorer.status(
            [_finding("F-1", severity=FindingSeverity.CRITICAL)],
            requirements,
            _quality(ParseQualityMode.FULL),
        )
        is ReviewStatus.BLOCKED
    )
    assert (
        scorer.status(
            [_finding("F-2", severity=FindingSeverity.MAJOR)],
            requirements,
            _quality(ParseQualityMode.FULL),
        )
        is ReviewStatus.NEEDS_WORK
    )
    assert (
        scorer.status(
            [_finding("F-3", severity=FindingSeverity.INFO)],
            requirements,
            _quality(ParseQualityMode.FULL),
        )
        is ReviewStatus.READY_FOR_REVIEW
    )
    assert (
        scorer.status([], requirements, _quality(ParseQualityMode.LIMITED))
        is ReviewStatus.NEEDS_WORK
    )
    assert (
        scorer.status([], requirements, _quality(ParseQualityMode.BLOCKED))
        is ReviewStatus.BLOCKED
    )


def test_scores_are_explainable_and_capped_for_limited_quality() -> None:
    scorer = ReviewScorer()
    findings = [
        _finding("F-1", category=ReviewCategory.LEXICAL, severity=FindingSeverity.MINOR),
        _finding(
            "F-2",
            category=ReviewCategory.INTERNAL_CONTRADICTION,
            severity=FindingSeverity.MAJOR,
        ),
    ]
    requirements = RequirementsReport(failed=1)

    score = scorer.score(
        findings,
        requirements,
        _quality(ParseQualityMode.LIMITED),
    )

    assert score.structure == 100
    assert score.language == 97
    assert score.consistency == 90
    assert score.completeness == 90
    assert score.overall <= 70


def test_counts_and_recommendation_priorities() -> None:
    scorer = ReviewScorer()
    findings = [
        _finding("F-1", severity=FindingSeverity.CRITICAL),
        _finding("F-2", severity=FindingSeverity.MAJOR),
        _finding("F-3", severity=FindingSeverity.MINOR),
        _finding("F-4", severity=FindingSeverity.INFO),
    ]

    counts = scorer.counts(findings)
    recommendations = RecommendationBuilder().build(findings)

    assert (counts.critical, counts.major, counts.minor, counts.info) == (1, 1, 1, 1)
    assert recommendations[0].priority is RecommendationPriority.BLOCKING
    assert recommendations[1].priority is RecommendationPriority.IMPORTANT
    assert recommendations[2].priority is RecommendationPriority.MINOR
    assert recommendations[3].priority is RecommendationPriority.QUESTION
