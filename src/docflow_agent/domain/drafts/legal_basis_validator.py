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

_NUMBER_RE = re.compile(r"\d+")
_NON_WORD_RE = re.compile(r"[^а-яёa-z0-9]+")


class LegalBasisValidator:
    """Обогащает legal_bases реестровыми данными и ставит флаги проверки."""

    def __init__(self, copy_detector: DraftCopyDetector | None = None) -> None:
        self._copy_detector = copy_detector or DraftCopyDetector()

    def apply(
        self,
        document: DraftDocument,
        context: LegalContext,
    ) -> DraftDocument:
        data = document.model_dump(mode="json")
        data["legal_context"] = context.model_dump(mode="json")
        acts = self._acts(context)
        used: list[RegistryAct] = []
        unverified = False

        for base in data.get("legal_bases") or []:
            matched = self._find_act(base, acts)
            if matched is None:
                unverified = True
                continue
            self._enrich(base, matched)
            used.append(matched)

        self._add_source_facts(data, context, used)
        self._add_review_flags(data, context, unverified=unverified)
        self._add_copy_flags(data, document, context)
        return DraftDocument.model_validate(data)

    def _acts(self, context: LegalContext) -> list[RegistryAct]:
        acts: list[RegistryAct] = []
        for check in context.references:
            if check.matched_act is not None:
                acts.append(check.matched_act)
            acts.extend(check.similar_acts)
        acts.extend(context.similar_acts)
        return list({act.id: act for act in acts}.values())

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
        }
        for act in [*verified, *used]:
            fact_id = f"registry-{act.id}"
            if fact_id in facts:
                continue
            facts[fact_id] = {
                "id": fact_id,
                "statement": "Правовое основание проверено по локальному реестру",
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
    ) -> None:
        flags = {
            flag.get("code"): flag
            for flag in data.get("review_flags") or []
        }
        not_found = [
            check for check in context.references
            if check.status is LegalReferenceStatus.NOT_FOUND
        ]
        similar = [
            check for check in context.references
            if check.status is LegalReferenceStatus.SIMILAR
        ]

        if not_found and "LEGAL_BASIS_NOT_FOUND" not in flags:
            flags["LEGAL_BASIS_NOT_FOUND"] = ReviewFlag(
                code="LEGAL_BASIS_NOT_FOUND",
                message=(
                    "Не найдены в реестре: "
                    + "; ".join(self._reference_label(check) for check in not_found)
                    + ". Проверьте реквизиты или подтвердите основание."
                ),
            ).model_dump(mode="json")

        if similar and "LEGAL_BASIS_SIMILAR_FOUND" not in flags:
            flags["LEGAL_BASIS_SIMILAR_FOUND"] = ReviewFlag(
                code="LEGAL_BASIS_SIMILAR_FOUND",
                message=(
                    "Точные акты не найдены; подобраны похожие: "
                    + "; ".join(self._reference_label(check) for check in similar)
                    + ". Проверьте их применимость."
                ),
            ).model_dump(mode="json")

        if unverified and "LEGAL_BASIS_UNVERIFIED" not in flags:
            flags["LEGAL_BASIS_UNVERIFIED"] = ReviewFlag(
                code="LEGAL_BASIS_UNVERIFIED",
                message=(
                    "Часть правовых оснований не совпала с реестром. "
                    "Не использовать без юридической проверки."
                ),
            ).model_dump(mode="json")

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

        if not_found or unverified:
            missing = {
                item.get("path"): item
                for item in data.get("missing_fields") or []
            }
            missing.setdefault(
                "/legal_bases",
                MissingField(
                    path="/legal_bases",
                    question=(
                        "Часть правовых оснований не найдена в реестре. "
                        "Уточните реквизиты или подтвердите основание."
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
