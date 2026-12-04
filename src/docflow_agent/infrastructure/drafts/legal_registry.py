"""Проверка правовых ссылок по базе документов."""

import re
from datetime import date as date_type
from datetime import datetime
from uuid import UUID

from ...schemas.drafts.legal_context import LegalContext
from ...schemas.drafts.legal_reference import LegalReference
from ...schemas.drafts.legal_reference_check import LegalReferenceCheck
from ...schemas.drafts.legal_reference_extraction import LegalReferenceExtraction
from ...schemas.drafts.legal_reference_status import LegalReferenceStatus
from ...schemas.drafts.registry_act import RegistryAct
from ...schemas.drafts.registry_match_type import RegistryMatchType
from ..postgres.database import Database
from ..postgres.models.document import Document
from ..postgres.repositories.document_repository import DocumentRepository

_DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y")
_NUMBER_RE = re.compile(r"\d+")


class LegalRegistry:
    """Проверяет точный акт по базе, затем ищет похожие по смыслу."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def resolve(self, extraction: LegalReferenceExtraction) -> LegalContext:
        checks: list[LegalReferenceCheck] = []
        similar: dict[str, RegistryAct] = {}
        notes: list[str] = []

        async with self._database.session() as session:
            repository = DocumentRepository(session)
            for reference in extraction.references:
                check = await self._check_reference(repository, reference)
                checks.append(check)
                for act in check.similar_acts:
                    similar.setdefault(act.id, act)
                if check.status is LegalReferenceStatus.NOT_FOUND:
                    notes.append(
                        f"Акт «{self._label(reference)}» не найден в базе документов."
                    )
                elif check.status is LegalReferenceStatus.SIMILAR:
                    notes.append(
                        f"Точный акт «{self._label(reference)}» не найден; "
                        "подобраны похожие акты для проверки."
                    )

            for query in extraction.search_queries:
                for act in await self._search(repository, query, limit=5):
                    similar.setdefault(act.id, act)

        if not extraction.references and not similar:
            notes.append("В базе документов не найдено актов, подходящих под запрос.")

        return LegalContext(
            references=checks,
            similar_acts=list(similar.values())[:12],
            notes=list(dict.fromkeys(notes)),
        )

    async def attach_documents(
        self,
        context: LegalContext,
        document_ids: list[UUID],
    ) -> LegalContext:
        """Добавляет выбранные пользователем документы как точные основания."""
        if not document_ids:
            return context

        checks = list(context.references)
        existing = {
            check.matched_act.id
            for check in checks
            if check.matched_act is not None
        }

        async with self._database.session() as session:
            repository = DocumentRepository(session)
            for document_id in document_ids:
                document = await repository.get(document_id)
                if document is None:
                    continue
                act = self._from_document(
                    document,
                    score=1.0,
                    match_type=RegistryMatchType.REGISTRY,
                )
                if act.id in existing:
                    continue
                existing.add(act.id)
                checks.append(
                    LegalReferenceCheck(
                        reference=LegalReference(
                            act_type=document.doc_type,
                            date=(
                                document.document_date.isoformat()
                                if document.document_date
                                else None
                            ),
                            number=document.number,
                            title=document.title,
                            raw=self._act_label(document),
                        ),
                        status=LegalReferenceStatus.FOUND,
                        matched_act=act,
                        note="Загруженный пользователем документ-основание.",
                    )
                )

        return context.model_copy(update={"references": checks})

    async def _check_reference(
        self,
        repository: DocumentRepository,
        reference: LegalReference,
    ) -> LegalReferenceCheck:
        date_value = self._parse_date(reference.date)
        if reference.number:
            candidates = await repository.find_by_number(
                reference.number,
                document_date=date_value,
            )
            for candidate in candidates:
                if self._same_number(candidate.number or "", reference.number):
                    return LegalReferenceCheck(
                        reference=reference,
                        status=LegalReferenceStatus.FOUND,
                        matched_act=self._from_document(
                            candidate,
                            score=0.95,
                            match_type=RegistryMatchType.NUMBER,
                        ),
                        note="Найдено в базе документов по номеру.",
                    )

        query = reference.title or reference.raw or reference.number
        if query:
            similar = await self._search(repository, query, limit=5)
            if similar:
                return LegalReferenceCheck(
                    reference=reference,
                    status=LegalReferenceStatus.SIMILAR,
                    similar_acts=similar,
                    note="Точный акт не найден; найдены похожие по смыслу.",
                )

        return LegalReferenceCheck(
            reference=reference,
            status=LegalReferenceStatus.NOT_FOUND,
            note="Акт не найден в базе документов.",
        )

    async def _search(
        self,
        repository: DocumentRepository,
        query: str,
        *,
        limit: int,
    ) -> list[RegistryAct]:
        results = await repository.search(query, limit=limit)
        acts: list[RegistryAct] = []
        for index, document in enumerate(results):
            score = max(0.1, round(0.8 - index * 0.07, 2))
            acts.append(
                self._from_document(
                    document,
                    score=score,
                    match_type=RegistryMatchType.SEMANTIC,
                )
            )
        return acts

    def _from_document(
        self,
        document: Document,
        *,
        score: float,
        match_type: RegistryMatchType,
    ) -> RegistryAct:
        act_date = document.document_date or document.publish_date
        excerpt = (document.text or "").strip()
        return RegistryAct(
            id=f"document:{document.id}",
            title=document.title,
            act_type=document.doc_type,
            number=document.number,
            date=act_date.isoformat() if act_date else None,
            issuer=document.authority,
            region=document.region,
            status=None,
            source_url=document.url or document.file_url,
            excerpt=excerpt[:600] or None,
            score=score,
            match_type=match_type,
        )

    def _parse_date(self, value: str | None) -> date_type | None:
        if not value:
            return None
        cleaned = value.strip()
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(cleaned, fmt).date()
            except ValueError:
                continue
        return None

    def _same_number(self, first: str, second: str) -> bool:
        first_digits = _NUMBER_RE.findall(first)
        second_digits = _NUMBER_RE.findall(second)
        if first_digits and second_digits:
            return first_digits[0].lstrip("0") == second_digits[0].lstrip("0")
        normalized_first = first.casefold().replace(" ", "").replace("-", "")
        normalized_second = second.casefold().replace(" ", "").replace("-", "")
        return bool(normalized_first) and normalized_first == normalized_second

    def _label(self, reference: LegalReference) -> str:
        return (
            reference.raw
            or reference.title
            or reference.number
            or reference.act_type
            or "без реквизитов"
        )

    def _act_label(self, document: Document) -> str:
        parts = [
            document.doc_type,
            document.number,
            f"«{document.title}»" if document.title else None,
        ]
        return " ".join(part for part in parts if part)
