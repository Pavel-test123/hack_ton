"""Сценарий поиска внутренних противоречий."""

from pydantic import ValidationError

from ...core.exceptions.llm_error import LLMError
from ...infrastructure.llm.contradiction_judge import LLMContradictionJudge
from ...schemas.review.act_document import ActDocument
from ...schemas.review.claim import Claim
from ...schemas.review.contradiction_candidate import ContradictionCandidate
from ...schemas.review.contradiction_type import ContradictionType
from ...schemas.review.contradiction_verdict import ContradictionVerdict
from ...schemas.review.contradiction_verdict_status import (
    ContradictionVerdictStatus,
)
from ...schemas.review.evidence_source import EvidenceSource
from ...schemas.review.finding_evidence import FindingEvidence
from ...schemas.review.finding_severity import FindingSeverity
from ...schemas.review.review_category import ReviewCategory
from ...schemas.review.review_finding import ReviewFinding
from ..review.claim_extractor import ClaimExtractor
from ..review.contradiction_candidate_generator import (
    ContradictionCandidateGenerator,
)
from ..review.heuristic_contradiction_judge import HeuristicContradictionJudge

_TITLES: dict[ContradictionType, str] = {
    ContradictionType.DEADLINE_CONFLICT: "Разные сроки одного требования",
    ContradictionType.PERIODICITY_CONFLICT: "Разная периодичность одного требования",
    ContradictionType.VALUE_CONFLICT: "Разные значения одного показателя",
    ContradictionType.DATE_CONFLICT: "Разные даты вступления в силу",
    ContradictionType.MODALITY_CONFLICT: "Несовместимые модальности",
    ContradictionType.DEFINITION_CONFLICT: "Разные определения одного понятия",
}
_REQUIREMENTS: dict[ContradictionType, str] = {
    ContradictionType.DEADLINE_CONFLICT: "R10",
    ContradictionType.PERIODICITY_CONFLICT: "R10",
    ContradictionType.DATE_CONFLICT: "R11",
}


class DetectContradictionsUseCase:
    """Генерирует кандидатов, судит их LLM и возвращает находки."""

    def __init__(
        self,
        extractor: ClaimExtractor,
        generator: ContradictionCandidateGenerator,
        judge: LLMContradictionJudge,
        fallback: HeuristicContradictionJudge,
    ) -> None:
        self._extractor = extractor
        self._generator = generator
        self._judge = judge
        self._fallback = fallback

    async def execute(
        self,
        document: ActDocument,
        claims: list[Claim] | None = None,
    ) -> list[ReviewFinding]:
        extracted = claims if claims is not None else self._extractor.extract(document)
        candidates = self._generator.generate(extracted)
        findings: list[ReviewFinding] = []

        for candidate in candidates:
            try:
                verdict = await self._judge.judge(candidate)
            except (LLMError, ValidationError):
                verdict = await self._fallback.judge(candidate)
            if verdict.status is not ContradictionVerdictStatus.CONTRADICTION:
                continue
            findings.append(
                self._finding(candidate, verdict, len(findings) + 1)
            )
        return findings

    def _finding(
        self,
        candidate: ContradictionCandidate,
        verdict: ContradictionVerdict,
        index: int,
    ) -> ReviewFinding:
        contradiction_type = (
            verdict.contradiction_type
            or (candidate.types[0] if candidate.types else None)
        )
        title = (
            _TITLES.get(contradiction_type, "Возможное противоречие")
            if contradiction_type
            else "Возможное противоречие"
        )
        return ReviewFinding(
            id=f"K-{index:03d}",
            category=ReviewCategory.INTERNAL_CONTRADICTION,
            type=(
                contradiction_type.value
                if contradiction_type
                else "internal_contradiction"
            ),
            severity=verdict.severity,
            title=title,
            evidence=[
                self._evidence(candidate.claim_a),
                self._evidence(candidate.claim_b),
            ],
            requirement_id=(
                _REQUIREMENTS.get(contradiction_type)
                if contradiction_type
                else None
            ),
            explanation=verdict.explanation or " ".join(candidate.reasons),
            recommendation=verdict.recommendation,
            confidence=verdict.confidence,
            requires_legal_review=verdict.severity
            in {FindingSeverity.CRITICAL, FindingSeverity.MAJOR},
        )

    def _evidence(self, claim: Claim) -> FindingEvidence:
        return FindingEvidence(
            source=EvidenceSource.DOCUMENT,
            unit_id=claim.unit_id,
            page_from=claim.page_from,
            page_to=claim.page_to,
            quote=claim.quote,
            path=claim.path,
            confidence=claim.confidence,
        )
