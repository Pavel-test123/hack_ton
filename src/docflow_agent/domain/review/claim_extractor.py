"""Детерминированное извлечение нормативных утверждений."""

import re

from ...schemas.review.act_document import ActDocument
from ...schemas.review.act_unit import ActUnit
from ...schemas.review.act_unit_kind import ActUnitKind
from ...schemas.review.claim import Claim
from ...schemas.review.claim_modality import ClaimModality

_SENTENCE_RE = re.compile(r"(?<=[.!?;])\s+(?=[А-ЯЁA-Z0-9«])")

_MODALITY_PATTERNS: tuple[tuple[ClaimModality, re.Pattern[str]], ...] = (
    (
        ClaimModality.PROHIBITION,
        re.compile(
            r"\b(?:запрещается|не\s+допускается|не\s+вправе|не\s+может|не\s+могут)\b",
            re.IGNORECASE,
        ),
    ),
    (
        ClaimModality.DEFINITION,
        re.compile(
            r"\b(?:понимается|означает|определяется\s+как|признается)\b",
            re.IGNORECASE,
        ),
    ),
    (
        ClaimModality.PERMISSION,
        re.compile(
            r"\b(?:вправе|имеет\s+право|имеют\s+право|может|могут|допускается)\b",
            re.IGNORECASE,
        ),
    ),
    (
        ClaimModality.OBLIGATION,
        re.compile(
            r"\b(?:обязан[а-я]*|должен|должна|должно|должны|необходимо|следует|"
            r"устанавливает|устанавливается|утверждает|утверждается|обеспечивает|"
            r"предоставляет|предоставляется|направляет|разрабатывает|осуществляет|"
            r"возлагается|установить|утвердить|обеспечить|возложить|предоставить|"
            r"направить|разработать|осуществлять)\b",
            re.IGNORECASE,
        ),
    ),
    (
        ClaimModality.OTHER,
        re.compile(
            r"\b(?:вступает\s+в\s+силу|распространяется|применяется|подлежит|"
            r"контроль|осуществляется)\b",
            re.IGNORECASE,
        ),
    ),
)

_PREDICATE_RE = re.compile(
    r"\b(?:обязан[а-я]*|должен|должна|должно|должны|вправе|имеет\s+право|"
    r"может|могут|запрещается|не\s+допускается|не\s+вправе|не\s+может|"
    r"устанавливает|устанавливается|утверждает|утверждается|обеспечивает|"
    r"предоставляет|предоставляется|направляет|разрабатывает|осуществляет|"
    r"возлагается|установить|утвердить|обеспечить|возложить|предоставить|"
    r"направить|разработать|осуществлять|вступает\s+в\s+силу|распространяется|"
    r"применяется|подлежит|понимается|означает)\b",
    re.IGNORECASE,
)
_MODAL_ACTION_RE = re.compile(
    r"\b(?:обязан[а-я]*|должен|должна|должно|должны|вправе|может|могут)\s+"
    r"([а-яё]+(?:\s+[а-яё]+){0,2})",
    re.IGNORECASE,
)
_DEADLINE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:не\s+позднее|до)\s+\d{1,2}\s+(?:числа|дня|рабочего\s+дня)\b[^,.;]*",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bв\s+течение\s+\d+\s+(?:рабочих\s+)?(?:дней|месяцев|лет|недель)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:ежедневно|еженедельно|ежемесячно|ежеквартально|ежегодно)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:с|до)\s+\d{1,2}\s+[а-яё]+\s+\d{4}\s*(?:года|г\.)?", re.IGNORECASE),
    re.compile(r"\b(?:с|до)\s+\d{2}\.\d{2}\.\d{4}\b"),
)
_VALUE_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|процент(?:а|ов)?|руб(?:лей|ля)?|"
    r"тыс(?:\.|яч)?|млн|млрд|дней|месяцев|лет|раз)\b",
    re.IGNORECASE,
)
_CONDITION_RE = re.compile(
    r"\b(?:при|в\s+случае|если|в\s+целях|для)\s+[^,.;]{3,120}",
    re.IGNORECASE,
)
_SCOPE_RE = re.compile(
    r"\b(?:в\s+отношении|на\s+территории|распространяется\s+на)\s+[^,.;]{3,120}",
    re.IGNORECASE,
)
_ACTOR_MARKERS: tuple[str, ...] = (
    "орган",
    "организация",
    "гражданин",
    "граждане",
    "лицо",
    "лица",
    "правительство",
    "губернатор",
    "министерство",
    "служба",
    "учреждение",
    "предприятие",
)


class ClaimExtractor:
    """Извлекает утверждения по модальным маркерам и реквизитам нормы."""

    def extract(self, document: ActDocument) -> list[Claim]:
        claims: list[Claim] = []
        seen: set[tuple[str, str]] = set()

        for unit in document.units:
            if unit.kind not in {
                ActUnitKind.CLAUSE,
                ActUnitKind.SUBCLAUSE,
                ActUnitKind.PARAGRAPH,
            }:
                continue
            for sentence in self._sentences(unit.text):
                key = (unit.id, self._normalize(sentence))
                if key in seen:
                    continue
                claim = self._claim(unit, sentence, len(claims) + 1)
                if claim is None:
                    continue
                seen.add(key)
                claims.append(claim)
        return claims

    def _claim(
        self,
        unit: ActUnit,
        sentence: str,
        index: int,
    ) -> Claim | None:
        modality = self._modality(sentence)
        if modality is None:
            return None
        predicate = _PREDICATE_RE.search(sentence)
        actor = self._actor(sentence, predicate)
        action = self._action(sentence, predicate)
        object_text = self._object(sentence, predicate)
        return Claim(
            id=f"C-{index:03d}",
            unit_id=unit.id,
            path=unit.path or None,
            page_from=unit.page_from,
            page_to=unit.page_to,
            quote=sentence,
            actor=actor,
            action=action,
            object=object_text,
            condition=self._condition(sentence),
            deadline=self._first_match_in(_DEADLINE_PATTERNS, sentence),
            modality=modality,
            scope=self._first_match(_SCOPE_RE, sentence),
            value=self._first_match(_VALUE_RE, sentence),
            confidence=0.85 if modality is not ClaimModality.OTHER else 0.65,
        )

    def _sentences(self, text: str) -> list[str]:
        parts = _SENTENCE_RE.split(text)
        return [part.strip() for part in parts if len(part.strip()) >= 15]

    def _modality(self, sentence: str) -> ClaimModality | None:
        for modality, pattern in _MODALITY_PATTERNS:
            if pattern.search(sentence):
                return modality
        return None

    def _actor(self, sentence: str, predicate: re.Match[str] | None) -> str | None:
        if predicate is None or predicate.start() < 3:
            return None
        actor = sentence[: predicate.start()].strip(" ,.;:—-")
        if len(actor) < 3:
            return None
        return actor[:120]

    def _action(self, sentence: str, predicate: re.Match[str] | None) -> str | None:
        modal_action = _MODAL_ACTION_RE.search(sentence)
        if modal_action:
            return modal_action.group(1).casefold().strip()
        if predicate:
            return predicate.group(0).casefold().strip()
        return None

    def _condition(self, sentence: str) -> str | None:
        match = _CONDITION_RE.search(sentence)
        if match is None:
            return None
        condition = match.group(0).strip(" ,.;:—-")
        normalized = condition.casefold()
        for marker in _ACTOR_MARKERS:
            position = normalized.find(f" {marker}")
            if position > 0:
                condition = condition[:position].strip(" ,.;:—-")
                break
        return condition or None

    def _object(self, sentence: str, predicate: re.Match[str] | None) -> str | None:
        if predicate is None:
            return None
        tail = sentence[predicate.end() :].strip(" ,.;:—-")
        if not tail:
            return None
        return tail[:160]

    def _first_match(
        self,
        pattern: re.Pattern[str],
        text: str,
    ) -> str | None:
        match = pattern.search(text)
        return match.group(0).strip() if match else None

    def _first_match_in(
        self,
        patterns: tuple[re.Pattern[str], ...],
        text: str,
    ) -> str | None:
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                return match.group(0).strip()
        return None

    def _normalize(self, value: str) -> str:
        return re.sub(r"\s+", " ", value.casefold()).strip()
