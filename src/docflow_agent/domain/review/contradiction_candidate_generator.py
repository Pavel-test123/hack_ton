"""Генерация кандидатов на внутренние противоречия."""

import re
from itertools import combinations
from typing import TypeVar

from ...schemas.review.claim import Claim
from ...schemas.review.claim_modality import ClaimModality
from ...schemas.review.contradiction_candidate import ContradictionCandidate
from ...schemas.review.contradiction_type import ContradictionType

_DATE_HINT_RE = re.compile(
    r"\b\d{1,2}\s+[а-яё]+\s+\d{4}\b|\b\d{2}\.\d{2}\.\d{4}\b",
    re.IGNORECASE,
)
_PERIODICITY_RE = re.compile(
    r"\b(?:ежедневно|еженедельно|ежемесячно|ежеквартально|ежегодно)\b",
    re.IGNORECASE,
)
_TOKEN_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)
_INCOMPATIBLE_MODALITIES = (
    {ClaimModality.OBLIGATION, ClaimModality.PROHIBITION},
    {ClaimModality.PERMISSION, ClaimModality.PROHIBITION},
)
_Unique = TypeVar("_Unique")


class ContradictionCandidateGenerator:
    """Сравнивает утверждения и оставляет только потенциальные конфликты."""

    def __init__(self, max_candidates: int = 100) -> None:
        self._max_candidates = max_candidates

    def generate(self, claims: list[Claim]) -> list[ContradictionCandidate]:
        candidates: list[ContradictionCandidate] = []
        for first, second in combinations(claims, 2):
            types, reasons = self._compare(first, second)
            if not types:
                continue
            candidates.append(
                ContradictionCandidate(
                    id=f"CC-{len(candidates) + 1:03d}",
                    claim_a=first,
                    claim_b=second,
                    types=types,
                    reasons=reasons,
                    score=self._score(first, second, types),
                )
            )
        candidates.sort(key=lambda item: item.score, reverse=True)
        return candidates[: self._max_candidates]

    def _compare(
        self,
        first: Claim,
        second: Claim,
    ) -> tuple[list[ContradictionType], list[str]]:
        if self._normalize(first.quote) == self._normalize(second.quote):
            return [], []

        same_actor = self._similar(first.actor, second.actor)
        same_action = self._similar(first.action, second.action)
        same_object = self._similar(first.object, second.object)

        if first.actor and second.actor and not same_actor:
            return [], []
        if (
            first.action
            and second.action
            and not same_action
            and not same_object
        ):
            return [], []
        if not self._shared_context(
            first=first,
            second=second,
            same_actor=same_actor,
            same_action=same_action,
            same_object=same_object,
        ):
            return [], []

        types: list[ContradictionType] = []
        reasons: list[str] = []

        first_deadline = self._normalize(first.deadline)
        second_deadline = self._normalize(second.deadline)
        if first_deadline and second_deadline and first_deadline != second_deadline:
            first_periodicity = self._periodicity(first)
            second_periodicity = self._periodicity(second)
            if (
                first_periodicity
                and second_periodicity
                and first_periodicity != second_periodicity
            ):
                types.append(ContradictionType.PERIODICITY_CONFLICT)
                reasons.append(
                    f"Разная периодичность: «{first_periodicity}» и "
                    f"«{second_periodicity}»."
                )
            elif self._is_date(first.deadline) or self._is_date(second.deadline):
                types.append(ContradictionType.DATE_CONFLICT)
                reasons.append(
                    f"Разные даты: «{first.deadline}» и «{second.deadline}»."
                )
            elif "вступает в силу" in (first.action or "") or "вступает в силу" in (
                second.action or ""
            ):
                types.append(ContradictionType.DATE_CONFLICT)
                reasons.append(
                    f"Разные даты: «{first.deadline}» и «{second.deadline}»."
                )
            else:
                types.append(ContradictionType.DEADLINE_CONFLICT)
                reasons.append(
                    f"Разные сроки: «{first.deadline}» и «{second.deadline}»."
                )

        first_value = self._normalize(first.value)
        second_value = self._normalize(second.value)
        if first_value and second_value and first_value != second_value:
            types.append(ContradictionType.VALUE_CONFLICT)
            reasons.append(
                f"Разные значения: «{first.value}» и «{second.value}»."
            )

        if (
            {first.modality, second.modality} in _INCOMPATIBLE_MODALITIES
            and same_actor
            and same_action
            and (same_object or not first.object or not second.object)
        ):
            types.append(ContradictionType.MODALITY_CONFLICT)
            reasons.append(
                "Несовместимые модальности: "
                f"«{first.modality.value}» и «{second.modality.value}»."
            )

        if (
            first.modality is ClaimModality.DEFINITION
            and second.modality is ClaimModality.DEFINITION
            and same_actor
            and self._normalize(first.object) != self._normalize(second.object)
        ):
            types.append(ContradictionType.DEFINITION_CONFLICT)
            reasons.append("Одно понятие определено по-разному.")

        return self._unique(types), self._unique(reasons)

    def _shared_context(
        self,
        *,
        first: Claim,
        second: Claim,
        same_actor: bool,
        same_action: bool,
        same_object: bool,
    ) -> bool:
        if first.object and second.object and not same_object:
            return False
        if same_actor and (same_action or same_object):
            return True
        return bool(
            first.action
            and second.action
            and same_action
            and first.object
            and second.object
            and same_object
        )

    def _score(
        self,
        first: Claim,
        second: Claim,
        types: list[ContradictionType],
    ) -> float:
        score = 0.5 + 0.1 * len(types)
        if self._similar(first.action, second.action):
            score += 0.15
        if self._similar(first.object, second.object):
            score += 0.15
        if (
            first.value
            and second.value
            and self._normalize(first.value) != self._normalize(second.value)
        ):
            score += 0.05
        return round(min(score, 0.95), 4)

    def _periodicity(self, claim: Claim) -> str | None:
        match = _PERIODICITY_RE.search(claim.deadline or "")
        if match is None:
            match = _PERIODICITY_RE.search(claim.quote)
        return match.group(0).casefold() if match else None

    def _is_date(self, value: str | None) -> bool:
        return bool(value and _DATE_HINT_RE.search(value))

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
            return True
        union = first_tokens | second_tokens
        return len(first_tokens & second_tokens) / len(union) >= 0.3

    def _normalize(self, value: str | None) -> str:
        if not value:
            return ""
        return re.sub(r"\s+", " ", value.casefold()).strip()

    def _unique(self, values: list[_Unique]) -> list[_Unique]:
        return list(dict.fromkeys(values))
