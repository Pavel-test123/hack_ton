"""Эвристический судья для кандидатов на противоречие."""

from ...schemas.review.contradiction_candidate import ContradictionCandidate
from ...schemas.review.contradiction_type import ContradictionType
from ...schemas.review.contradiction_verdict import ContradictionVerdict
from ...schemas.review.contradiction_verdict_status import ContradictionVerdictStatus
from ...schemas.review.finding_severity import FindingSeverity

_PRIORITY: dict[ContradictionType, int] = {
    ContradictionType.MODALITY_CONFLICT: 6,
    ContradictionType.DATE_CONFLICT: 5,
    ContradictionType.VALUE_CONFLICT: 4,
    ContradictionType.PERIODICITY_CONFLICT: 3,
    ContradictionType.DEADLINE_CONFLICT: 2,
    ContradictionType.DEFINITION_CONFLICT: 1,
}
_SEVERITY: dict[ContradictionType, FindingSeverity] = {
    ContradictionType.MODALITY_CONFLICT: FindingSeverity.CRITICAL,
    ContradictionType.DATE_CONFLICT: FindingSeverity.CRITICAL,
    ContradictionType.VALUE_CONFLICT: FindingSeverity.CRITICAL,
    ContradictionType.PERIODICITY_CONFLICT: FindingSeverity.MAJOR,
    ContradictionType.DEADLINE_CONFLICT: FindingSeverity.MAJOR,
    ContradictionType.DEFINITION_CONFLICT: FindingSeverity.MAJOR,
}
_RECOMMENDATION: dict[ContradictionType, str] = {
    ContradictionType.MODALITY_CONFLICT: (
        "Выбрать одну модальность: обязанность, право или запрет."
    ),
    ContradictionType.DATE_CONFLICT: (
        "Оставить одну дату вступления в силу и убрать вторую."
    ),
    ContradictionType.VALUE_CONFLICT: (
        "Сверить значения и оставить одно согласованное значение."
    ),
    ContradictionType.PERIODICITY_CONFLICT: (
        "Выбрать одну периодичность и привести сроки к единой формуле."
    ),
    ContradictionType.DEADLINE_CONFLICT: (
        "Выбрать один срок исполнения и исправить второй пункт."
    ),
    ContradictionType.DEFINITION_CONFLICT: (
        "Оставить одно определение понятия и убрать расхождение."
    ),
}


class HeuristicContradictionJudge:
    """Подтверждает кандидатов по формальным признакам без LLM."""

    async def judge(
        self,
        candidate: ContradictionCandidate,
    ) -> ContradictionVerdict:
        if not candidate.types:
            return ContradictionVerdict(
                status=ContradictionVerdictStatus.UNKNOWN,
                explanation="Нет формальных признаков противоречия.",
                confidence=0.0,
            )
        contradiction_type = max(
            candidate.types,
            key=lambda item: _PRIORITY.get(item, 0),
        )
        return ContradictionVerdict(
            status=ContradictionVerdictStatus.CONTRADICTION,
            contradiction_type=contradiction_type,
            severity=_SEVERITY.get(contradiction_type, FindingSeverity.MAJOR),
            explanation=" ".join(candidate.reasons),
            recommendation=_RECOMMENDATION.get(
                contradiction_type,
                "Проверить формулировки вручную.",
            ),
            confidence=min(0.9, max(0.6, candidate.score)),
        )
