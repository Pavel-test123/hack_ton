"""Сверка правовых оснований проекта с найденным контекстом."""

import re

from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.legal_context import LegalContext
from ...schemas.drafts.legal_reference_check import LegalReferenceCheck
from ...schemas.drafts.legal_reference_status import LegalReferenceStatus
from ...schemas.drafts.missing_field import MissingField
from ...schemas.drafts.registry_act import RegistryAct
from ...schemas.drafts.review_flag import ReviewFlag
from .draft_copy_detector import DraftCopyDetector
from .placeholder_detector import PlaceholderDetector

_NUMBER_RE = re.compile(r"\d+")
_NON_WORD_RE = re.compile(r"[^а-яёa-z0-9]+")


class LegalBasisValidator:
    """Оставляет только проверенные основания и обогащает их реестром."""

    def __init__(
        self,
        copy_detector: DraftCopyDetector | None = None,
        placeholder_detector: PlaceholderDetector | None = None,
    ) -> None:
        self._copy_detector = copy_detector or DraftCopyDetector()
        self._placeholders = placeholder_detector or PlaceholderDetector()

    def apply(
        self,
        document: DraftDocument,
        context: LegalContext,
    ) -> DraftDocument:
        data = document.model_dump(mode="json")
        data["legal_context"] = context.model_dump(mode="json")
        acts = self._acts(context)
        used: list[RegistryAct] = []
        kept: list[dict] = []
        dropped: list[str] = []
        seen: set[str] = set()

        for base in data.get("legal_bases") or []:
            if not isinstance(base, dict) or self._is_placeholder_base(base):
                dropped.append(self._base_label(base))
                continue
            matched = self._find_act(base, acts)
            if matched is None:
                dropped.append(self._base_label(base))
                continue
            if matched.id in seen:
                continue
            self._enrich(base, matched)
            kept.append(base)
            used.append(matched)
            seen.add(matched.id)

        if not kept:
            for act in self._exact_acts(context):
                if act.id in seen:
                    continue
                kept.append(self._base_from_act(act))
                used.append(act)
                seen.add(act.id)

        data["legal_bases"] = kept
        self._add_source_facts(data, context, used)
        self._add_review_flags(
            data,
            context,
            unverified=bool(dropped),
            dropped=dropped,
            has_bases=bool(kept),
        )
        self._add_copy_flags(data, document, context)
        return DraftDocument.model_validate(data)

    def _acts(self, context: LegalContext) -> list[RegistryAct]:
        acts: list[RegistryAct] = []
        for check in context.references:
            if check.matched_act is not None:
                acts.append(check.matched_act)
            acts.extend(check.similar_acts)
        acts.extend(context.similar_acts)
        by_id: dict[str, RegistryAct] = {}
        for act in acts:
            current = by_id.get(act.id)
            if current is None or self._is_better_match(act, current):
                by_id[act.id] = act
        return list(by_id.values())

    def _is_better_match(self, candidate: RegistryAct, current: RegistryAct) -> bool:
        precedence = {
            "registry": 4,
            "number": 3,
            "title": 2,
            "semantic": 1,
        }
        candidate_rank = precedence.get(candidate.match_type.value, 0)
        current_rank = precedence.get(current.match_type.value, 0)
        return (candidate_rank, candidate.score) > (current_rank, current.score)

    def _exact_acts(self, context: LegalContext) -> list[RegistryAct]:
        acts: list[RegistryAct] = []
        for check in context.references:
            if (
                check.status
                in {
                    LegalReferenceStatus.FOUND,
                    LegalReferenceStatus.AI_SUGGESTED,
                }
                and check.matched_act is not None
            ):
                acts.append(check.matched_act)
        return acts

    def _find_act(
        self,
        base: dict,
        acts: list[RegistryAct],
    ) -> RegistryAct | None:
        number = base.get("number")
        title = base.get("title")
        for act in acts:
            if number and act.number and self._same_number(number, act.number):
                return act
            if title and act.title and self._same_title(title, act.title):
                return act
        return None

    def _enrich(self, base: dict, act: RegistryAct) -> None:
        base["kind"] = act.act_type or base.get("kind")
        base["date"] = act.date or base.get("date")
        base["number"] = act.number or base.get("number")
        base["title"] = act.title or base.get("title")
        base["source_url"] = act.source_url or base.get("source_url")
        base["verification"] = act.match_type.value

    def _base_from_act(self, act: RegistryAct) -> dict:
        return {
            "kind": act.act_type,
            "date": act.date,
            "number": act.number,
            "title": act.title,
            "source_url": act.source_url,
            "verification": act.match_type.value,
        }

    def _is_placeholder_base(self, base: dict) -> bool:
        title = base.get("title")
        number = base.get("number")
        title_ok = isinstance(title, str) and not self._placeholders.is_placeholder(
            title
        )
        number_ok = (
            isinstance(number, str)
            and not self._placeholders.is_placeholder(number)
        )
        return not title_ok and not number_ok

    def _base_label(self, base: dict) -> str:
        if not isinstance(base, dict):
            return "без реквизитов"
        return (
            base.get("title")
            or base.get("number")
            or base.get("raw")
            or "без реквизитов"
        )

    def _base_matches_act(self, base: dict, act: RegistryAct) -> bool:
        number = base.get("number")
        title = base.get("title")
        if number and act.number and self._same_number(number, act.number):
            return True
        if title and act.title and self._same_title(title, act.title):
            return True
        return False

    def _add_source_facts(
        self,
        data: dict,
        context: LegalContext,
        used: list[RegistryAct],
    ) -> None:
        verified = [
            check.matched_act
            for check in context.references
            if check.matched_act is not None
        ]
        facts = {
            fact.get("id"): fact
            for fact in data.get("source_facts") or []
            if isinstance(fact, dict) and fact.get("id")
        }
        for act in [*verified, *used]:
            fact_id = f"registry-{act.id}"
            if fact_id in facts:
                continue
            facts[fact_id] = {
                "id": fact_id,
                "statement": "Правовое основание проверено по базе документов",
                "document": self._act_label(act),
                "page": None,
                "verification": act.match_type.value,
            }
        data["source_facts"] = list(facts.values())

    def _add_review_flags(
        self,
        data: dict,
        context: LegalContext,
        *,
        unverified: bool,
        dropped: list[str],
        has_bases: bool,
    ) -> None:
        flags = {
            flag.get("code"): flag
            for flag in data.get("review_flags") or []
            if isinstance(flag, dict) and flag.get("code")
        }
        not_found = [
            check for check in context.references
            if check.status is LegalReferenceStatus.NOT_FOUND
        ]
        similar = [
            check for check in context.references
            if check.status is LegalReferenceStatus.SIMILAR
        ]
        ai_suggested = [
            check for check in context.references
            if check.status is LegalReferenceStatus.AI_SUGGESTED
        ]
        exact_ids = {
            check.matched_act.id
            for check in context.references
            if check.status is LegalReferenceStatus.FOUND
            and check.matched_act is not None
        }
        similar_acts = [
            act for act in context.similar_acts if act.id not in exact_ids
        ]

        if not has_bases and not_found and "LEGAL_BASIS_NOT_FOUND" not in flags:
            flags["LEGAL_BASIS_NOT_FOUND"] = ReviewFlag(
                code="LEGAL_BASIS_NOT_FOUND",
                message=(
                    "Не найдены в реестре: "
                    + "; ".join(self._reference_label(check) for check in not_found)
                    + ". Проверьте реквизиты или подтвердите основание."
                ),
            ).model_dump(mode="json")

        if (
            not has_bases
            and (similar or similar_acts)
            and "LEGAL_BASIS_SIMILAR_FOUND" not in flags
        ):
            similar_labels = [
                self._reference_label(check) for check in similar
            ] or [self._act_label(act) for act in similar_acts[:3]]
            flags["LEGAL_BASIS_SIMILAR_FOUND"] = ReviewFlag(
                code="LEGAL_BASIS_SIMILAR_FOUND",
                message=(
                    "Точные акты не найдены; подобраны похожие: "
                    + "; ".join(label for label in similar_labels if label)
                    + ". Проверьте их применимость."
                ),
            ).model_dump(mode="json")

        if unverified and "LEGAL_BASIS_UNVERIFIED" not in flags:
            flags["LEGAL_BASIS_UNVERIFIED"] = ReviewFlag(
                code="LEGAL_BASIS_UNVERIFIED",
                message=(
                    "Пользовательские правовые основания не найдены в реестре "
                    "и исключены из проекта: "
                    + "; ".join(label for label in dropped if label)
                    + ". Уточните реквизиты."
                ),
            ).model_dump(mode="json")

        if not has_bases:
            flags["NO_VERIFIED_LEGAL_BASIS"] = ReviewFlag(
                code="NO_VERIFIED_LEGAL_BASIS",
                message=(
                    "В проекте нет проверенного правового основания. "
                    "Добавьте точные реквизиты акта или подтвердите похожий акт."
                ),
            ).model_dump(mode="json")

        used_bases = data.get("legal_bases") or []
        used_ai = [
            check
            for check in ai_suggested
            if check.matched_act is not None
            and any(
                self._base_matches_act(base, check.matched_act)
                for base in used_bases
            )
        ]
        if used_ai:
            flags["LEGAL_BASIS_AI_SUGGESTED"] = ReviewFlag(
                code="LEGAL_BASIS_AI_SUGGESTED",
                message=(
                    "Часть оснований предложена ИИ-контуром и не подтверждена "
                    "в официальных источниках. Требуется юридическая проверка: "
                    + "; ".join(
                        self._reference_label(check) for check in used_ai
                    )
                ),
            ).model_dump(mode="json")

        if has_bases:
            flags.pop("LEGAL_BASIS_NOT_FOUND", None)
            flags.pop("LEGAL_BASIS_SIMILAR_FOUND", None)
            flags.pop("NO_VERIFIED_LEGAL_BASIS", None)

        flags.setdefault(
            "LEGAL_REVIEW_REQUIRED",
            ReviewFlag(
                code="LEGAL_REVIEW_REQUIRED",
                message=(
                    "Проверить вид акта, полномочия, основания, вступление в силу, "
                    "опубликование и комплектность по Регламенту."
                ),
            ).model_dump(mode="json"),
        )
        data["review_flags"] = list(flags.values())

        if has_bases:
            data["missing_fields"] = [
                item
                for item in data.get("missing_fields") or []
                if item.get("path") != "/legal_bases"
            ]
        else:
            missing = {
                item.get("path"): item
                for item in data.get("missing_fields") or []
            }
            missing.setdefault(
                "/legal_bases",
                MissingField(
                    path="/legal_bases",
                    question=(
                        "Проверенное правовое основание не найдено. Укажите "
                        "реквизиты акта или выберите его из похожих актов."
                    ),
                ).model_dump(mode="json"),
            )
            data["missing_fields"] = list(missing.values())

    def _add_copy_flags(
        self,
        data: dict,
        document: DraftDocument,
        context: LegalContext,
    ) -> None:
        copy_flags = self._copy_detector.check(document, context)
        if not copy_flags:
            return
        flags = list(data.get("review_flags") or [])
        existing = {flag.get("message") for flag in flags}
        for flag in copy_flags:
            if flag.message not in existing:
                flags.append(flag.model_dump(mode="json"))
        data["review_flags"] = flags

    def _same_number(self, first: str, second: str) -> bool:
        first_digits = _NUMBER_RE.findall(first)
        second_digits = _NUMBER_RE.findall(second)
        if first_digits and second_digits:
            return first_digits[0].lstrip("0") == second_digits[0].lstrip("0")
        return self._normalize(first) == self._normalize(second)

    def _same_title(self, first: str, second: str) -> bool:
        first_normalized = self._normalize(first)
        second_normalized = self._normalize(second)
        if len(first_normalized) < 12 or len(second_normalized) < 12:
            return False
        return (
            first_normalized in second_normalized
            or second_normalized in first_normalized
        )

    def _normalize(self, value: str) -> str:
        return " ".join(_NON_WORD_RE.sub(" ", value.casefold()).split())

    def _act_label(self, act: RegistryAct) -> str:
        parts = [act.act_type, act.number, f"«{act.title}»"]
        return " ".join(part for part in parts if part)

    def _reference_label(self, check: LegalReferenceCheck) -> str:
        reference = check.reference
        return (
            reference.raw
            or reference.title
            or reference.number
            or reference.act_type
            or "без реквизитов"
        )
