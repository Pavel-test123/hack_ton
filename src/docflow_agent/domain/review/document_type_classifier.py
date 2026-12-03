"""Детерминированное определение типа правового акта."""

import re

from ...schemas.drafts.draft_type import DraftType
from ...schemas.review.act_document import ActDocument
from ...schemas.review.act_unit_kind import ActUnitKind
from ...schemas.review.type_candidate import TypeCandidate
from ...schemas.review.type_detection import TypeDetection
from ...schemas.review.type_detection_status import TypeDetectionStatus

_NUMBER_SUFFIX_RE = re.compile(r"\d+\s*[-–—]\s*(рп|п|у|р)\b")
_OPERATIVE_FORMULA_RE = re.compile(r"\b(постановляет|постановляю)\b")

_KIND_WEIGHTS: dict[str, dict[DraftType, int]] = {
    "постановление": {DraftType.GOVERNMENT_RESOLUTION: 4},
    "распоряжение": {
        DraftType.GOVERNMENT_ORDER: 3,
        DraftType.GOVERNOR_ORDER: 3,
    },
    "указ": {DraftType.GOVERNOR_DECREE: 4},
}

_ISSUER_WEIGHTS: dict[str, dict[DraftType, int]] = {
    "правительство": {
        DraftType.GOVERNMENT_RESOLUTION: 3,
        DraftType.GOVERNMENT_ORDER: 3,
    },
    "губернатор": {
        DraftType.GOVERNOR_DECREE: 3,
        DraftType.GOVERNOR_ORDER: 3,
    },
}

_FORMULA_WEIGHTS: dict[str, dict[DraftType, int]] = {
    "постановляет": {DraftType.GOVERNMENT_RESOLUTION: 4},
    "постановляю": {DraftType.GOVERNOR_DECREE: 4},
}

_SUFFIX_WEIGHTS: dict[str, DraftType] = {
    "рп": DraftType.GOVERNMENT_ORDER,
    "п": DraftType.GOVERNMENT_RESOLUTION,
    "у": DraftType.GOVERNOR_DECREE,
    "р": DraftType.GOVERNOR_ORDER,
}


class DocumentTypeClassifier:
    """Сопоставляет реквизиты документа четырём поддерживаемым профилям."""

    def classify(self, document: ActDocument) -> TypeDetection:
        scores: dict[DraftType, int] = {item: 0 for item in DraftType}
        evidence: dict[DraftType, list[str]] = {item: [] for item in DraftType}
        strong_types: set[DraftType] = set()
        conflicts: list[str] = []

        kind = self._resolve_kind(
            self._first_non_empty(
                self._normalize(document.metadata.printed_kind),
                self._scan_kind(document),
            )
        )
        if kind:
            for draft_type, weight in _KIND_WEIGHTS.get(kind, {}).items():
                self._add(scores, evidence, draft_type, weight, f"вид акта: {kind}")
            if kind in {"постановление", "указ"}:
                strong_types.update(_KIND_WEIGHTS[kind])

        issuer = self._first_non_empty(
            self._normalize(document.metadata.issuer),
            self._scan_issuer(document),
        )
        if issuer:
            for marker, weights in _ISSUER_WEIGHTS.items():
                if marker in issuer:
                    for draft_type, weight in weights.items():
                        self._add(
                            scores,
                            evidence,
                            draft_type,
                            weight,
                            f"автор: {issuer}",
                        )
                    break

        formula_text = self._normalize(document.metadata.preamble)
        match = _OPERATIVE_FORMULA_RE.search(formula_text)
        if match is None:
            formula_text = self._scan_formula(document)
            match = _OPERATIVE_FORMULA_RE.search(formula_text)
        if match:
            formula_word = match.group(1)
            for draft_type, weight in _FORMULA_WEIGHTS.get(formula_word, {}).items():
                self._add(
                    scores,
                    evidence,
                    draft_type,
                    weight,
                    f"формула: {formula_word}",
                )
            strong_types.update(_FORMULA_WEIGHTS[formula_word])

        suffix = self._first_non_empty(
            self._number_suffix(document.metadata.registration_number),
            self._scan_number_suffix(document),
        )
        if suffix and suffix in _SUFFIX_WEIGHTS:
            draft_type = _SUFFIX_WEIGHTS[suffix]
            self._add(
                scores,
                evidence,
                draft_type,
                2,
                f"суффикс номера: -{suffix}",
            )
            strong_types.add(draft_type)

        if len(strong_types) > 1:
            conflicts.append(
                "Сильные признаки указывают на разные типы: "
                + ", ".join(sorted(item.value for item in strong_types))
            )

        candidates = [
            TypeCandidate(
                document_type=draft_type,
                score=scores[draft_type],
                evidence=evidence[draft_type],
            )
            for draft_type in DraftType
            if scores[draft_type] > 0
        ]
        candidates.sort(key=lambda item: item.score, reverse=True)

        top_score = candidates[0].score if candidates else 0
        second_score = candidates[1].score if len(candidates) > 1 else 0
        gap = top_score - second_score

        if conflicts:
            return TypeDetection(
                status=TypeDetectionStatus.AMBIGUOUS,
                document_type=None,
                confidence=self._confidence(top_score, gap, detected=False),
                evidence=candidates[0].evidence if candidates else [],
                candidates=candidates,
                conflicts=conflicts,
            )

        if top_score < 3:
            return TypeDetection(
                status=TypeDetectionStatus.UNKNOWN,
                confidence=0.0,
                candidates=candidates,
            )

        if gap < 2:
            return TypeDetection(
                status=TypeDetectionStatus.AMBIGUOUS,
                confidence=self._confidence(top_score, gap, detected=False),
                evidence=candidates[0].evidence,
                candidates=candidates,
            )

        return TypeDetection(
            status=TypeDetectionStatus.DETECTED,
            document_type=candidates[0].document_type,
            confidence=self._confidence(top_score, gap, detected=True),
            evidence=candidates[0].evidence,
            candidates=candidates,
        )

    def _add(
        self,
        scores: dict[DraftType, int],
        evidence: dict[DraftType, list[str]],
        draft_type: DraftType,
        weight: int,
        source: str,
    ) -> None:
        scores[draft_type] += weight
        evidence[draft_type].append(source)

    def _confidence(self, top_score: int, gap: int, *, detected: bool) -> float:
        if top_score <= 0:
            return 0.0
        value = (top_score + max(gap, 0)) / 12 if detected else top_score / 12
        return round(min(1.0, value), 4)

    def _first_non_empty(self, *values: str | None) -> str:
        for value in values:
            if value and value.strip():
                return value.strip()
        return ""

    def _normalize(self, value: str | None) -> str:
        if not value:
            return ""
        text = value.casefold().replace("ё", "е")
        return re.sub(r"\s+", " ", text).strip()

    def _resolve_kind(self, value: str) -> str:
        for kind in _KIND_WEIGHTS:
            if kind in value:
                return kind
        return ""

    def _scan_kind(self, document: ActDocument) -> str:
        for unit in document.units[:8]:
            if unit.kind not in {ActUnitKind.HEADER, ActUnitKind.OTHER}:
                continue
            text = self._normalize(unit.text)
            for kind in _KIND_WEIGHTS:
                if kind in text:
                    return kind
        return ""

    def _scan_issuer(self, document: ActDocument) -> str:
        for unit in document.units[:8]:
            text = self._normalize(unit.text)
            for marker in _ISSUER_WEIGHTS:
                if marker in text:
                    return text
        return ""

    def _scan_formula(self, document: ActDocument) -> str:
        for unit in document.units:
            if unit.kind not in {
                ActUnitKind.PREAMBLE,
                ActUnitKind.PARAGRAPH,
                ActUnitKind.OTHER,
            }:
                continue
            text = self._normalize(unit.text)
            if _OPERATIVE_FORMULA_RE.search(text):
                return text
        return ""

    def _scan_number_suffix(self, document: ActDocument) -> str:
        for unit in document.units[:10]:
            match = _NUMBER_SUFFIX_RE.search(self._normalize(unit.text))
            if match:
                return match.group(1)
        return ""

    def _number_suffix(self, value: str | None) -> str:
        match = _NUMBER_SUFFIX_RE.search(self._normalize(value))
        return match.group(1) if match else ""
