"""Сборка рекомендаций из находок."""

from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.recommendation import Recommendation
from ...schemas.review.recommendation_priority import RecommendationPriority
from ...schemas.review.review_finding import ReviewFinding

_PRIORITY: dict[FindingSeverity, RecommendationPriority] = {
    FindingSeverity.CRITICAL: RecommendationPriority.BLOCKING,
    FindingSeverity.MAJOR: RecommendationPriority.IMPORTANT,
    FindingSeverity.MINOR: RecommendationPriority.MINOR,
    FindingSeverity.INFO: RecommendationPriority.QUESTION,
}
_ORDER: dict[FindingSeverity, int] = {
    FindingSeverity.CRITICAL: 0,
    FindingSeverity.MAJOR: 1,
    FindingSeverity.MINOR: 2,
    FindingSeverity.INFO: 3,
}


class RecommendationBuilder:
    """Превращает находки в упорядоченный список действий."""

    def build(self, findings: list[ReviewFinding]) -> list[Recommendation]:
        ordered = sorted(
            findings,
            key=lambda item: _ORDER.get(item.severity, 9),
        )
        recommendations: list[Recommendation] = []
        for index, finding in enumerate(ordered, start=1):
            target = None
            if finding.evidence:
                target = finding.evidence[0].path or finding.evidence[0].unit_id
            recommendations.append(
                Recommendation(
                    id=f"REC-{index:03d}",
                    finding_id=finding.id,
                    priority=_PRIORITY.get(
                        finding.severity,
                        RecommendationPriority.IMPORTANT,
                    ),
                    action=finding.recommendation or finding.title,
                    target=target,
                    rationale=finding.explanation,
                    requires_legal_review=finding.requires_legal_review,
                )
            )
        return recommendations
