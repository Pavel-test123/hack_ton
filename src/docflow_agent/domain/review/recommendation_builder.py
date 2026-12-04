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
    """Группирует одинаковые действия и объединяет их цели."""

    def build(self, findings: list[ReviewFinding]) -> list[Recommendation]:
        ordered = sorted(
            (
                finding
                for finding in findings
                if finding.severity is not FindingSeverity.INFO
            ),
            key=lambda item: _ORDER.get(item.severity, 9),
        )
        groups: dict[tuple[RecommendationPriority, str, bool], list[ReviewFinding]] = {}
        for finding in ordered:
            action = self._action(finding)
            priority = _PRIORITY.get(
                finding.severity,
                RecommendationPriority.IMPORTANT,
            )
            key = (priority, action.casefold(), finding.requires_legal_review)
            groups.setdefault(key, []).append(finding)

        recommendations: list[Recommendation] = []
        for index, ((priority, _, requires_legal_review), items) in enumerate(
            groups.items(),
            start=1,
        ):
            targets = self._targets(items)
            recommendations.append(
                Recommendation(
                    id=f"REC-{index:03d}",
                    finding_id=items[0].id,
                    finding_ids=[item.id for item in items],
                    priority=priority,
                    action=self._action(items[0]),
                    target="; ".join(targets) if targets else None,
                    targets=targets,
                    rationale=self._rationale(items),
                    requires_legal_review=requires_legal_review,
                )
            )
        return recommendations

    def _action(self, finding: ReviewFinding) -> str:
        return (finding.recommendation or finding.title).strip()

    def _targets(self, findings: list[ReviewFinding]) -> list[str]:
        targets = [
            target
            for finding in findings
            for target in (
                evidence.path or evidence.unit_id
                for evidence in finding.evidence
            )
            if target
        ]
        return list(dict.fromkeys(targets))

    def _rationale(self, findings: list[ReviewFinding]) -> str | None:
        values = [
            finding.explanation
            for finding in findings
            if finding.explanation
        ]
        return values[0] if values else None
