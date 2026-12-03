"""Сценарий смысловой сверки с внешними нормами."""

from pydantic import ValidationError

from ...core.exceptions.llm_error import LLMError
from ...infrastructure.llm.external_conflict_judge import LLMExternalConflictJudge
from ...schemas.review.act_document import ActDocument
from ...schemas.review.claim import Claim
from ...schemas.review.evidence_source import EvidenceSource
from ...schemas.review.external_conflict_candidate import ExternalConflictCandidate
from ...schemas.review.external_conflict_type import ExternalConflictType
from ...schemas.review.external_conflict_verdict import ExternalConflictVerdict
from ...schemas.review.external_conflict_verdict_status import (
    ExternalConflictVerdictStatus,
)
from ...schemas.review.finding_evidence import FindingEvidence
from ...schemas.review.norm_record import NormRecord
from ...schemas.review.review_category import ReviewCategory
from ...schemas.review.review_finding import ReviewFinding
from ..review.claim_extractor import ClaimExtractor
from ..review.heuristic_external_conflict_judge import (
    HeuristicExternalConflictJudge,
)
from ..review.norm_retriever import NormRetriever


class DetectExternalConflictsUseCase:
    """Ищет нормы, сравнивает их с утверждениями и возвращает находки."""

    def __init__(
        self,
        extractor: ClaimExtractor,
        retriever: NormRetriever,
        judge: LLMExternalConflictJudge,
        fallback: HeuristicExternalConflictJudge,
    ) -> None:
        self._extractor = extractor
        self._retriever = retriever
        self._judge = judge
        self._fallback = fallback

    async def execute(
        self,
        document: ActDocument,
        norms: list[NormRecord],
        *,
        top_k: int = 3,
    ) -> list[ReviewFinding]:
        if not norms:
            return []
        norm_list = [
            norm for norm in norms if not self._same_act(document, norm)
        ]
        if not norm_list:
            return []
        claims = self._extractor.extract(document)
        findings: list[ReviewFinding] = []
        seen: set[tuple[str, str]] = set()
        candidate_index = 0

        for claim in claims:
            for match in self._retriever.retrieve(claim, norm_list, top_k=top_k):
                key = (claim.id, match.norm.id)
                if key in seen:
                    continue
                seen.add(key)
                candidate_index += 1
                candidate = ExternalConflictCandidate(
                    id=f"EC-{candidate_index:03d}",
                    claim=claim,
                    norm=match.norm,
                    score=match.score,
                    matched_terms=match.matched_terms,
                )
                try:
                    verdict = await self._judge.judge(candidate)
                except (LLMError, ValidationError):
                    verdict = await self._fallback.judge(candidate)
                if (
                    verdict.status
                    is not ExternalConflictVerdictStatus.CONFLICT
                ):
                    continue
                findings.append(
                    self._finding(candidate, verdict, len(findings) + 1)
                )
        return findings

    def _finding(
        self,
        candidate: ExternalConflictCandidate,
        verdict: ExternalConflictVerdict,
        index: int,
    ) -> ReviewFinding:
        conflict_type = verdict.conflict_type or ExternalConflictType.OTHER
        return ReviewFinding(
            id=f"E-{index:03d}",
            category=ReviewCategory.EXTERNAL_CONFLICT,
            type=conflict_type.value,
            severity=verdict.severity,
            title="Возможное противоречие с внешним актом",
            evidence=[
                self._claim_evidence(candidate.claim),
                self._norm_evidence(candidate.norm),
            ],
            explanation=verdict.explanation,
            recommendation=verdict.recommendation
            or "Передать пару цитат юристу для проверки.",
            confidence=verdict.confidence,
            requires_legal_review=True,
        )

    def _claim_evidence(self, claim: Claim) -> FindingEvidence:
        return FindingEvidence(
            source=EvidenceSource.DOCUMENT,
            unit_id=claim.unit_id,
            page_from=claim.page_from,
            page_to=claim.page_to,
            quote=claim.quote,
            path=claim.path,
            confidence=claim.confidence,
        )

    def _norm_evidence(self, norm: NormRecord) -> FindingEvidence:
        return FindingEvidence(
            source=EvidenceSource.EXTERNAL_ACT,
            page_from=1,
            quote=norm.text,
            act_title=norm.act_title,
            act_number=norm.act_number,
            act_date=norm.act_date.isoformat(),
            act_article=norm.article,
            act_edition=norm.edition,
            source_url=norm.source_url,
            confidence=0.9,
        )

    def _same_act(self, document: ActDocument, norm: NormRecord) -> bool:
        number = (document.metadata.registration_number or "").replace(" ", "").upper()
        if not number:
            return False
        return number == norm.act_number.replace(" ", "").upper()
