"""Дополнение правового контекста проверенными основаниями из каталога."""

import re

from ...infrastructure.rules.legal_basis_catalog import LegalBasisCatalog
from ...schemas.drafts.legal_context import LegalContext
from ...schemas.drafts.legal_reference import LegalReference
from ...schemas.drafts.legal_reference_check import LegalReferenceCheck
from ...schemas.drafts.legal_reference_status import LegalReferenceStatus
from ...schemas.drafts.registry_act import RegistryAct


class LegalBasisSearch:
    """Ищет подходящие акты в каталоге и добавляет их в LegalContext."""

    def __init__(self, catalog: LegalBasisCatalog) -> None:
        self._catalog = catalog

    def enrich(
        self,
        context: LegalContext,
        *,
        text: str,
        limit: int = 3,
    ) -> LegalContext:
        acts = self._catalog.search(text, limit=limit)
        if not acts:
            return context

        existing = {
            self._key(act)
            for act in self._known_acts(context)
        }
        checks: list[LegalReferenceCheck] = []
        for act in acts:
            key = self._key(act)
            if key in existing:
                continue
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
                    status=LegalReferenceStatus.FOUND,
                    matched_act=act,
                    note="Найдено в каталоге проверенных правовых оснований.",
                )
            )

        if not checks:
            return context

        notes = [
            *context.notes,
            "Подобраны проверенные правовые основания из каталога.",
        ]
        return context.model_copy(
            update={
                "references": [*context.references, *checks],
                "notes": list(dict.fromkeys(notes)),
            }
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
