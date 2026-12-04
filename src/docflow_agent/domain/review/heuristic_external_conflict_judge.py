"""Консервативный fallback-судья для внешних конфликтов."""

import re

from ...schemas.review.external_conflict_candidate import ExternalConflictCandidate
from ...schemas.review.external_conflict_type import ExternalConflictType
from ...schemas.review.external_conflict_verdict import ExternalConflictVerdict
from ...schemas.review.external_conflict_verdict_status import (
    ExternalConflictVerdictStatus,
)
from ...schemas.review.finding_severity import FindingSeverity

_DATE_RE = re.compile(
    r"\b\d{1,2}\s+[а-яё]+\s+\d{4}\b|\b\d{2}\.\d{2}\.\d{4}\b",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:%|дней|месяцев|лет|рублей|руб)\b", re.IGNORECASE)


class HeuristicExternalConflictJudge:
    """Подтверждает только явные формальные расхождения."""

    async def judge(
        self,
        candidate: ExternalConflictCandidate,
    ) -> ExternalConflictVerdict:
        claim_text = candidate.claim.quote.casefold()
        norm_text = candidate.norm.text.casefold()

        if candidate.score < 0.2:
            return ExternalConflictVerdict(
                status=ExternalConflictVerdictStatus.UNKNOWN,
                explanation="Смысловая близость утверждения и нормы слишком низкая.",
                confidence=0.0,
            )

        if "без согласования" in claim_text and "по согласованию" in norm_text:
            return self._conflict(
                candidate,
                ExternalConflictType.HIGHER_NORM_CONFLICT,
                "Проект допускает действие без согласования, "
                "а внешняя норма требует согласование.",
            )
        if "не распространяется" in claim_text and "распространяется" in norm_text:
            return self._conflict(
                candidate,
                ExternalConflictType.HIGHER_NORM_CONFLICT,
                "Проект и внешняя норма по-разному определяют сферу действия.",
            )

        claim_date = _DATE_RE.search(candidate.claim.quote)
        norm_date = _DATE_RE.search(candidate.norm.text)
        if (
            claim_date
            and norm_date
            and "вступает в силу" in claim_text
            and "вступает в силу" in norm_text
            and claim_date.group(0) != norm_date.group(0)
        ):
            return self._conflict(
                candidate,
                ExternalConflictType.TEMPORAL_CONFLICT,
                "Даты вступления в силу в проекте и внешней норме различаются.",
            )

        claim_number = _NUMBER_RE.search(candidate.claim.quote)
        norm_number = _NUMBER_RE.search(candidate.norm.text)
        if (
            candidate.score >= 0.35
            and claim_number
            and norm_number
            and claim_number.group(0) != norm_number.group(0)
        ):
            return self._conflict(
                candidate,
                ExternalConflictType.VALUE_CONFLICT,
                "Числовые значения в проекте и внешней норме различаются.",
            )

        return ExternalConflictVerdict(
            status=ExternalConflictVerdictStatus.UNKNOWN,
            explanation="Формальных признаков конфликта недостаточно.",
            confidence=0.0,
        )

    def _conflict(
        self,
        candidate: ExternalConflictCandidate,
        conflict_type: ExternalConflictType,
        explanation: str,
    ) -> ExternalConflictVerdict:
        return ExternalConflictVerdict(
            status=ExternalConflictVerdictStatus.CONFLICT,
            conflict_type=conflict_type,
            severity=FindingSeverity.MAJOR,
            explanation=explanation,
            recommendation=(
                "Передать пару цитат юристу и проверить компетенцию "
                "и соотношение норм."
            ),
            confidence=min(0.8, max(0.55, candidate.score)),
        )
