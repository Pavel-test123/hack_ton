"""Эвристический судья для кандидатов на противоречие."""

import re

from ...schemas.review.contradiction_candidate import ContradictionCandidate
from ...schemas.review.contradiction_type import ContradictionType
from ...schemas.review.contradiction_verdict import ContradictionVerdict
from ...schemas.review.contradiction_verdict_status import ContradictionVerdictStatus
from ...schemas.review.finding_severity import FindingSeverity

_TOKEN_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)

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
        if not self._is_supported(candidate, contradiction_type):
            return ContradictionVerdict(
                status=ContradictionVerdictStatus.UNKNOWN,
                explanation=(
                    "Формальных признаков недостаточно: у утверждений "
                    "не совпадает субъект, действие или объект."
                ),
                confidence=0.0,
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

    def _is_supported(
        self,
        candidate: ContradictionCandidate,
        contradiction_type: ContradictionType,
    ) -> bool:
        first = candidate.claim_a
        second = candidate.claim_b
        same_actor = self._similar(first.actor, second.actor)
        same_action = self._similar(first.action, second.action)
        same_object = self._similar(first.object, second.object)
        objects_disagree = bool(
            first.object and second.object and not same_object
        )
        strong_context = bool(
            not objects_disagree
            and (
                (same_actor and (same_action or same_object))
                or (same_action and same_object)
            )
        )

        if contradiction_type is ContradictionType.MODALITY_CONFLICT:
            return bool(
                same_actor
                and same_action
                and (same_object or not first.object or not second.object)
            )
        if contradiction_type is ContradictionType.DEFINITION_CONFLICT:
            return same_actor
        if contradiction_type in {
            ContradictionType.DATE_CONFLICT,
            ContradictionType.DEADLINE_CONFLICT,
            ContradictionType.PERIODICITY_CONFLICT,
        }:
            return bool(
                strong_context
                and first.deadline
                and second.deadline
                and first.deadline != second.deadline
            )
        if contradiction_type is ContradictionType.VALUE_CONFLICT:
            return bool(
                strong_context
                and first.value
                and second.value
                and first.value != second.value
            )
        return False

    def _similar(self, first: str | None, second: str | None) -> bool:
        if not first or not second:
            return False
        normalized_first = self._normalize(first)
        normalized_second = self._normalize(second)
        if (
            normalized_first == normalized_second
            or normalized_first in normalized_second
            or normalized_second in normalized_first
        ):
            return True
        first_tokens = set(_TOKEN_RE.findall(normalized_first))
        second_tokens = set(_TOKEN_RE.findall(normalized_second))
        if not first_tokens or not second_tokens:
            return False
        union = first_tokens | second_tokens
        return len(first_tokens & second_tokens) / len(union) >= 0.3

    def _normalize(self, value: str) -> str:
        return re.sub(r"\s+", " ", value.casefold()).strip()
