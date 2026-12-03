"""Проверка ссылок на внешние акты через publication.pravo.gov.ru."""

import asyncio

from ...infrastructure.llm.reference_enricher import LLMReferenceEnricher
from ...infrastructure.parsing.publication_resolver import PublicationActResolver
from ...schemas.review.act_document import ActDocument
from ...schemas.review.evidence_source import EvidenceSource
from ...schemas.review.finding_evidence import FindingEvidence
from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.normative_reference import NormativeReference
from ...schemas.review.reference_info import ReferenceInfo
from ...schemas.review.review_category import ReviewCategory
from ...schemas.review.review_finding import ReviewFinding
from ..review.reference_batch_builder import ReferenceBatchBuilder
from ..review.reference_extractor import ReferenceExtractor
from ..review.reference_merger import ReferenceMerger


class ReviewReferencesUseCase:
    """Извлекает ссылки и проверяет их на официальном портале."""

    def __init__(
        self,
        extractor: ReferenceExtractor,
        resolver: PublicationActResolver,
        *,
        concurrency: int = 5,
        enricher: LLMReferenceEnricher | None = None,
        batch_builder: ReferenceBatchBuilder | None = None,
        merger: ReferenceMerger | None = None,
    ) -> None:
        self._extractor = extractor
        self._resolver = resolver
        self._semaphore = asyncio.Semaphore(concurrency)
        self._enricher = enricher
        self._batch_builder = batch_builder or ReferenceBatchBuilder()
        self._merger = merger or ReferenceMerger()

    async def execute(
        self,
        document: ActDocument,
    ) -> tuple[list[ReferenceInfo], list[ReviewFinding]]:
        references = self._extractor.extract(document)
        if not references:
            return [], []

        async def resolve_one(reference: NormativeReference) -> ReferenceInfo:
            async with self._semaphore:
                return await self._resolver.resolve(reference)

        infos = list(
            await asyncio.gather(
                *(resolve_one(reference) for reference in references)
            )
        )
        if self._enricher is not None:
            batch = self._batch_builder.build(references, infos)
            enrichments = await self._enricher.enrich(batch)
            infos = self._merger.merge(infos, enrichments)
        findings: list[ReviewFinding] = []
        for reference, info in zip(references, infos, strict=True):
            if not reference.number or reference.date is None:
                findings.append(
                    self._finding(
                        reference,
                        code="REFERENCE_INCOMPLETE",
                        severity=FindingSeverity.MINOR,
                        title="Неполные реквизиты ссылки",
                        explanation=(
                            "В ссылке не хватает номера или даты акта, "
                            "поэтому проверка на портале неполная."
                        ),
                        recommendation="Указать вид, дату и номер акта.",
                        index=len(findings) + 1,
                    )
                )
            if not info.found_in_registry:
                code = (
                    "REFERENCE_NOT_VERIFIED"
                    if "недоступен" in (info.notes or "")
                    else "REFERENCE_NOT_FOUND"
                )
                findings.append(
                    self._finding(
                        reference,
                        code=code,
                        severity=FindingSeverity.INFO,
                        title="Не найдено на publication.pravo.gov.ru",
                        explanation=info.notes or "Акт не найден на портале.",
                        recommendation=(
                            "Проверить ссылку по другому официальному источнику."
                        ),
                        index=len(findings) + 1,
                    )
                )
        return infos, findings

    def _finding(
        self,
        reference: NormativeReference,
        *,
        code: str,
        severity: FindingSeverity,
        title: str,
        explanation: str,
        recommendation: str,
        index: int,
    ) -> ReviewFinding:
        return ReviewFinding(
            id=f"RF-{index:03d}",
            category=ReviewCategory.REFERENCE,
            type=code,
            severity=severity,
            title=title,
            evidence=[
                FindingEvidence(
                    source=EvidenceSource.DOCUMENT,
                    unit_id=reference.unit_id,
                    page_from=reference.page_from,
                    page_to=reference.page_to,
                    quote=reference.quote,
                    path=reference.path,
                    confidence=0.9,
                )
            ],
            recommendation=recommendation,
            explanation=explanation,
            confidence=0.9,
            requires_legal_review=False,
        )
