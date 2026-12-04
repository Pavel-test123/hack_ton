"""ИИ-поиск правового обоснования с проверкой по базе и каталогу."""

import re

from ...infrastructure.drafts.legal_registry import LegalRegistry
from ...infrastructure.llm.legal_basis_searcher import LLMLegalBasisSearcher
from ...infrastructure.rules.legal_basis_catalog import LegalBasisCatalog
from ...schemas.drafts.legal_basis_candidate import LegalBasisCandidate
from ...schemas.drafts.legal_context import LegalContext
from ...schemas.drafts.legal_reference import LegalReference
from ...schemas.drafts.legal_reference_check import LegalReferenceCheck
from ...schemas.drafts.legal_reference_extraction import LegalReferenceExtraction
from ...schemas.drafts.legal_reference_status import LegalReferenceStatus
from ...schemas.drafts.registry_act import RegistryAct
from ...schemas.drafts.registry_match_type import RegistryMatchType


class LegalBasisSearch:
    """Сначала спрашивает ИИ, затем подтверждает акты официальными источниками."""

    def __init__(
        self,
        catalog: LegalBasisCatalog,
        searcher: LLMLegalBasisSearcher | None = None,
        registry: LegalRegistry | None = None,
    ) -> None:
        self._catalog = catalog
        self._searcher = searcher
        self._registry = registry

    async def enrich(
        self,
        context: LegalContext,
        *,
        text: str,
        limit: int = 6,
    ) -> LegalContext:
        checks = list(context.references)
        existing = {self._key(act) for act in self._known_acts(context)}
        notes = list(context.notes)
        confirmed = 0
        ai_added = 0
        unconfirmed: list[str] = []

        ai_candidates = await self._ai_candidates(context, text=text, limit=limit)
        unmatched: list[LegalBasisCandidate] = []
        for candidate in ai_candidates:
            catalog_act = self._catalog.find(
                number=candidate.number,
                date=candidate.date,
                title=candidate.title,
            )
            if catalog_act is not None:
                if self._add_check(
                    checks,
                    existing,
                    catalog_act,
                    note="Найдено ИИ-контуром и подтверждено каталогом.",
                ):
                    confirmed += 1
                continue
            unmatched.append(candidate)

        if unmatched:
            if self._registry is not None:
                verification = await self._registry.resolve(
                    LegalReferenceExtraction(
                        references=[
                            self._candidate_reference(candidate)
                            for candidate in unmatched
                        ],
                        search_queries=[],
                    )
                )
                for candidate, check in zip(
                    unmatched,
                    verification.references,
                    strict=False,
                ):
                    if (
                        check.status is LegalReferenceStatus.FOUND
                        and check.matched_act is not None
                    ):
                        if self._add_check(
                            checks,
                            existing,
                            check.matched_act,
                            note=(
                                "Найдено ИИ-контуром и подтверждено "
                                "базой документов."
                            ),
                        ):
                            confirmed += 1
                    elif self._add_ai_check(checks, existing, candidate):
                        ai_added += 1
                    else:
                        unconfirmed.append(self._candidate_label(candidate))
                notes.extend(verification.notes)
            else:
                for candidate in unmatched:
                    if self._add_ai_check(checks, existing, candidate):
                        ai_added += 1
                    else:
                        unconfirmed.append(
                            self._candidate_label(candidate)
                        )

        for act in self._catalog.search(text, limit=limit):
            self._add_check(
                checks,
                existing,
                act,
                note="Найдено в каталоге проверенных правовых оснований.",
            )

        catalog_added = len(checks) - len(context.references)
        if catalog_added > 0:
            notes.append(
                f"Подобрано проверенных правовых оснований: {catalog_added}."
            )
        if ai_candidates:
            notes.append(
                f"ИИ-контур предложил {len(ai_candidates)} оснований, "
                f"подтверждено {confirmed}, добавлено как ИИ-предложения "
                f"{ai_added}."
            )
        if unconfirmed:
            notes.append(
                "ИИ предложил, но не удалось подтвердить: "
                + "; ".join(unconfirmed[:5])
                + "."
            )

        if checks == context.references and notes == context.notes:
            return context
        return context.model_copy(
            update={
                "references": checks,
                "notes": list(dict.fromkeys(notes)),
            }
        )

    async def _ai_candidates(
        self,
        context: LegalContext,
        *,
        text: str,
        limit: int,
    ) -> list[LegalBasisCandidate]:
        if self._searcher is None:
            return []
        return await self._searcher.search(
            text=text,
            known_acts=self._known_acts(context),
            limit=limit,
        )

    def _candidate_reference(
        self,
        candidate: LegalBasisCandidate,
    ) -> LegalReference:
        return LegalReference(
            act_type=candidate.act_type,
            date=candidate.date,
            number=candidate.number,
            title=candidate.title,
            raw=self._candidate_label(candidate),
        )

    def _candidate_label(self, candidate: LegalBasisCandidate) -> str:
        parts = [candidate.act_type, candidate.number, candidate.title]
        return " ".join(part for part in parts if part) or "без реквизитов"

    def _add_check(
        self,
        checks: list[LegalReferenceCheck],
        existing: set[tuple[str, str]],
        act: RegistryAct,
        *,
        note: str,
        status: LegalReferenceStatus = LegalReferenceStatus.FOUND,
    ) -> bool:
        key = self._key(act)
        if key in existing:
            return False
        existing.add(key)
        checks.append(
            LegalReferenceCheck(
                reference=LegalReference(
                    act_type=act.act_type,
                    date=act.date,
                    number=act.number,
                    title=act.title,
                    raw=self._raw(act),
                ),
                status=status,
                matched_act=act,
                note=note,
            )
        )
        return True

    def _add_ai_check(
        self,
        checks: list[LegalReferenceCheck],
        existing: set[tuple[str, str]],
        candidate: LegalBasisCandidate,
    ) -> bool:
        if candidate.confidence < 0.7:
            return False
        if not (candidate.number and candidate.date and candidate.title):
            return False
        act = RegistryAct(
            id=f"ai:{candidate.number}:{candidate.date}",
            title=candidate.title,
            act_type=candidate.act_type,
            number=candidate.number,
            date=candidate.date,
            issuer=candidate.issuer,
            region=candidate.region,
            status="ai_suggested",
            source_url=candidate.source_url,
            excerpt=candidate.relevance,
            score=candidate.confidence,
            match_type=RegistryMatchType.AI,
        )
        return self._add_check(
            checks,
            existing,
            act,
            note=(
                "Предложено ИИ-контуром и не подтверждено в официальных "
                "источниках. Требуется юридическая проверка."
            ),
            status=LegalReferenceStatus.AI_SUGGESTED,
        )

    def _known_acts(self, context: LegalContext) -> list[RegistryAct]:
        acts: list[RegistryAct] = []
        for check in context.references:
            if check.matched_act is not None:
                acts.append(check.matched_act)
            acts.extend(check.similar_acts)
        acts.extend(context.similar_acts)
        return acts

    def _key(self, act: RegistryAct) -> tuple[str, str]:
        return (self._normalize_number(act.number or ""), act.date or "")

    def _normalize_number(self, value: str) -> str:
        text = value.casefold().replace("ё", "е")
        text = text.replace("–", "-").replace("—", "-")
        return re.sub(r"\s+", "", text)

    def _raw(self, act: RegistryAct) -> str:
        parts = [act.act_type, f"№ {act.number}" if act.number else None]
        if act.date:
            parts.append(f"от {act.date}")
        if act.title:
            parts.append(f"«{act.title}»")
        return " ".join(part for part in parts if part)
