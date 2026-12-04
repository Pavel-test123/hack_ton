"""Поиск ссылок и похожих актов в локальной базе документов."""

import re
from uuid import UUID

from ...core.logger import get_logger
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.models.document import Document
from ...infrastructure.postgres.repositories.document_repository import (
    DocumentRepository,
)
from ...schemas.review.act_document import ActDocument
from ...schemas.review.evidence_source import EvidenceSource
from ...schemas.review.finding_evidence import FindingEvidence
from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.local_document_info import LocalDocumentInfo
from ...schemas.review.reference_info import ReferenceInfo
from ...schemas.review.review_category import ReviewCategory
from ...schemas.review.review_finding import ReviewFinding

logger = get_logger(__name__)

_TOKEN_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)


class ReviewLocalDocumentsUseCase:
    """Сопоставляет ссылки проверяемого акта с локальной базой."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def execute(
        self,
        document: ActDocument,
        references: list[ReferenceInfo],
    ) -> tuple[list[ReferenceInfo], list[LocalDocumentInfo], list[ReviewFinding]]:
        try:
            async with self._database.session() as session:
                repository = DocumentRepository(session)
                enriched, matched_ids, findings = await self._match_references(
                    repository,
                    references,
                )
                related = await self._related_documents(
                    repository,
                    document,
                    exclude_ids=matched_ids,
                )
        except Exception:  # noqa: BLE001
            logger.exception("Локальный поиск документов недоступен")
            return references, [], []
        return enriched, related, findings

    async def _match_references(
        self,
        repository: DocumentRepository,
        references: list[ReferenceInfo],
    ) -> tuple[list[ReferenceInfo], set[UUID], list[ReviewFinding]]:
        enriched: list[ReferenceInfo] = []
        matched_ids: set[UUID] = set()
        findings: list[ReviewFinding] = []

        for reference in references:
            matches = await self._find_for_reference(repository, reference)
            if not matches:
                enriched.append(reference)
                continue
            local_matches = [
                self._to_info(document, kind, score)
                for document, kind, score in matches
            ]
            matched_ids.update(item.document_id for item in local_matches)
            enriched.append(
                reference.model_copy(update={"local_matches": local_matches})
            )
            if not reference.found_in_registry:
                findings.append(
                    self._finding(
                        reference,
                        code="REFERENCE_LOCAL_ONLY",
                        severity=FindingSeverity.INFO,
                        title="Ссылка найдена в локальной базе",
                        explanation=(
                            "На publication.pravo.gov.ru акт не найден, "
                            f"но в локальной базе есть «{local_matches[0].title}»."
                        ),
                        recommendation=(
                            "Сверить ссылку с локальной карточкой документа."
                        ),
                        index=len(findings) + 1,
                    )
                )
            if reference.title:
                best = local_matches[0]
                if (
                    best.match_kind == "number"
                    and self._title_similarity(reference.title, best.title) < 0.35
                ):
                    findings.append(
                        self._finding(
                            reference,
                            code="REFERENCE_LOCAL_TITLE_MISMATCH",
                            severity=FindingSeverity.MINOR,
                            title="Название ссылки расходится с локальной базой",
                            explanation=(
                                f"В ссылке указано «{reference.title}», "
                                f"в локальной базе — «{best.title}»."
                            ),
                            recommendation="Сверить название и реквизиты акта.",
                            index=len(findings) + 1,
                        )
                    )
        return enriched, matched_ids, findings

    async def _find_for_reference(
        self,
        repository: DocumentRepository,
        reference: ReferenceInfo,
    ) -> list[tuple[Document, str, float]]:
        matches: list[tuple[Document, str, float]] = []
        if reference.number:
            documents = await repository.find_by_number(
                reference.number,
                document_date=reference.date,
            )
            for document in documents:
                if self._number_matches(reference.number, document.number):
                    score = (
                        1.0
                        if reference.date is not None
                        and document.document_date == reference.date
                        else 0.9
                    )
                    matches.append((document, "number", score))
        if not matches and reference.title:
            documents = await repository.search(reference.title, limit=8)
            for document in documents:
                score = self._title_similarity(reference.title, document.title)
                if score >= 0.4:
                    matches.append((document, "title", score))
        matches.sort(key=lambda item: item[2], reverse=True)
        return matches[:3]

    async def _related_documents(
        self,
        repository: DocumentRepository,
        document: ActDocument,
        *,
        exclude_ids: set[UUID],
    ) -> list[LocalDocumentInfo]:
        query = document.metadata.title or self._body_text(document)[:300]
        if not query.strip():
            return []
        documents = await repository.search(query, limit=8)
        related: list[LocalDocumentInfo] = []
        for candidate in documents:
            if candidate.id in exclude_ids:
                continue
            if self._same_document(document, candidate):
                continue
            related.append(self._to_info(candidate, "related", 0.0))
            if len(related) >= 3:
                break
        return related

    def _to_info(
        self,
        document: Document,
        match_kind: str,
        score: float,
    ) -> LocalDocumentInfo:
        return LocalDocumentInfo(
            document_id=document.id,
            external_id=document.external_id,
            source=document.source,
            doc_type=document.doc_type,
            title=document.title,
            number=document.number,
            document_date=document.document_date,
            publish_date=document.publish_date,
            authority=document.authority,
            region=document.region,
            url=document.url,
            match_kind=match_kind,
            score=score,
        )

    def _same_document(self, document: ActDocument, candidate: Document) -> bool:
        title = document.metadata.title
        if title and self._title_similarity(title, candidate.title) >= 0.95:
            return True
        number = document.metadata.registration_number
        return bool(number and self._number_matches(number, candidate.number))

    def _number_matches(self, first: str | None, second: str | None) -> bool:
        normalized_first = self._normalize_number(first)
        normalized_second = self._normalize_number(second)
        if not normalized_first or not normalized_second:
            return False
        if normalized_first == normalized_second:
            return True
        if len(normalized_first) >= 3 and (
            normalized_first in normalized_second
            or normalized_second in normalized_first
        ):
            return True
        digits_first = re.sub(r"\D", "", normalized_first)
        digits_second = re.sub(r"\D", "", normalized_second)
        return bool(digits_first and digits_first == digits_second)

    def _normalize_number(self, value: str | None) -> str:
        if not value:
            return ""
        return (
            re.sub(r"[\s№]+", "", value.casefold())
            .replace("–", "-")
            .replace("—", "-")
        )

    def _title_similarity(self, first: str | None, second: str | None) -> float:
        normalized_first = self._normalize_text(first)
        normalized_second = self._normalize_text(second)
        if not normalized_first or not normalized_second:
            return 0.0
        if (
            normalized_first in normalized_second
            or normalized_second in normalized_first
        ):
            return 1.0
        first_tokens = set(_TOKEN_RE.findall(normalized_first))
        second_tokens = set(_TOKEN_RE.findall(normalized_second))
        if not first_tokens or not second_tokens:
            return 0.0
        return len(first_tokens & second_tokens) / len(first_tokens | second_tokens)

    def _normalize_text(self, value: str | None) -> str:
        if not value:
            return ""
        return re.sub(r"\s+", " ", value.casefold()).strip()

    def _body_text(self, document: ActDocument) -> str:
        return " ".join(
            unit.text
            for unit in document.units
            if not unit.path.startswith("/attachments/")
        )

    def _finding(
        self,
        reference: ReferenceInfo,
        *,
        code: str,
        severity: FindingSeverity,
        title: str,
        explanation: str,
        recommendation: str,
        index: int,
    ) -> ReviewFinding:
        return ReviewFinding(
            id=f"LD-{index:03d}",
            category=ReviewCategory.REFERENCE,
            type=code,
            severity=severity,
            title=title,
            evidence=[
                FindingEvidence(
                    source=EvidenceSource.DOCUMENT,
                    unit_id=reference.unit_id,
                    page_from=reference.page_from,
                    quote=reference.quote,
                    path=reference.path,
                    confidence=0.9,
                )
            ],
            requirement_id="R05",
            explanation=explanation,
            recommendation=recommendation,
            confidence=0.9,
            requires_legal_review=False,
        )
