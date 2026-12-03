"""Оценка и гейты по набору находок."""

from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.parse_quality_decision import ParseQualityDecision
from ...schemas.review.parse_quality_mode import ParseQualityMode
from ...schemas.review.requirements_report import RequirementsReport
from ...schemas.review.review_category import ReviewCategory
from ...schemas.review.review_counts import ReviewCounts
from ...schemas.review.review_finding import ReviewFinding
from ...schemas.review.review_score import ReviewScore
from ...schemas.review.review_status import ReviewStatus

_PENALTY: dict[FindingSeverity, int] = {
    FindingSeverity.CRITICAL: 25,
    FindingSeverity.MAJOR: 10,
    FindingSeverity.MINOR: 3,
    FindingSeverity.INFO: 0,
}


class ReviewScorer:
    """Считает подоценки, общий score и статус готовности."""

    def counts(self, findings: list[ReviewFinding]) -> ReviewCounts:
        return ReviewCounts(
            critical=sum(
                1 for item in findings if item.severity is FindingSeverity.CRITICAL
            ),
            major=sum(
                1 for item in findings if item.severity is FindingSeverity.MAJOR
            ),
            minor=sum(
                1 for item in findings if item.severity is FindingSeverity.MINOR
            ),
            info=sum(1 for item in findings if item.severity is FindingSeverity.INFO),
            total=len(findings),
        )

    def status(
        self,
        findings: list[ReviewFinding],
        requirements: RequirementsReport,
        quality: ParseQualityDecision,
    ) -> ReviewStatus:
        if quality.mode is ParseQualityMode.BLOCKED:
            return ReviewStatus.BLOCKED
        if any(item.severity is FindingSeverity.CRITICAL for item in findings):
            return ReviewStatus.BLOCKED
        if requirements.failed > 0:
            return ReviewStatus.NEEDS_WORK
        if quality.mode is ParseQualityMode.LIMITED:
            return ReviewStatus.NEEDS_WORK
        if any(item.severity is FindingSeverity.MAJOR for item in findings):
            return ReviewStatus.NEEDS_WORK
        return ReviewStatus.READY_FOR_REVIEW

    def score(
        self,
        findings: list[ReviewFinding],
        requirements: RequirementsReport,
        quality: ParseQualityDecision,
    ) -> ReviewScore:
        structure = self._deduct(findings, {ReviewCategory.STRUCTURE, ReviewCategory.TYPE})
        language = self._deduct(findings, {ReviewCategory.LEXICAL})
        consistency = self._deduct(
            findings,
            {ReviewCategory.INTERNAL_CONTRADICTION},
        )
        external = self._deduct(
            findings,
            {ReviewCategory.REFERENCE, ReviewCategory.EXTERNAL_CONFLICT},
        )
        completeness = max(0, 100 - requirements.failed * 10)

        overall = round(
            structure * 0.25
            + completeness * 0.2
            + language * 0.15
            + consistency * 0.2
            + external * 0.2
        )
        if quality.mode is ParseQualityMode.LIMITED:
            overall = min(overall, 70)
        if quality.mode is ParseQualityMode.BLOCKED:
            overall = 0
        return ReviewScore(
            overall=overall,
            structure=structure,
            completeness=completeness,
            language=language,
            consistency=consistency,
            external_compliance=external,
        )

    def _deduct(
        self,
        findings: list[ReviewFinding],
        categories: set[ReviewCategory],
    ) -> int:
        score = 100
        for finding in findings:
            if finding.category in categories:
                score -= _PENALTY[finding.severity]
        return max(0, score)
