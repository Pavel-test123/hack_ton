import pytest

from docflow_agent.core.exceptions.llm_error import LLMError
from docflow_agent.domain.review.claim_extractor import ClaimExtractor
from docflow_agent.domain.review.heuristic_external_conflict_judge import (
    HeuristicExternalConflictJudge,
)
from docflow_agent.domain.review.norm_retriever import NormRetriever
from docflow_agent.domain.use_cases.detect_external_conflicts import (
    DetectExternalConflictsUseCase,
)
from docflow_agent.infrastructure.llm.external_conflict_judge import (
    LLMExternalConflictJudge,
)
from docflow_agent.infrastructure.llm.prompts.external_conflict import (
    EXTERNAL_CONFLICT_SYSTEM_PROMPT,
    build_external_conflict_prompt,
)
from docflow_agent.infrastructure.rules.norm_corpus_catalog import (
    NormCorpusCatalog,
)
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_unit import ActUnit
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.external_conflict_candidate import (
    ExternalConflictCandidate,
)
from docflow_agent.schemas.review.external_conflict_type import ExternalConflictType
from docflow_agent.schemas.review.external_conflict_verdict_status import (
    ExternalConflictVerdictStatus,
)
from docflow_agent.schemas.review.norm_record import NormRecord
from docflow_agent.schemas.review.review_category import ReviewCategory

_CLAIM_TEXT = (
    "Орган исполнительной власти разрабатывает инструкцию по делопроизводству "
    "без согласования с органом исполнительной власти в области архивного дела."
)


def _norms() -> list[NormRecord]:
    return NormCorpusCatalog().load().norms


def _document(text: str = _CLAIM_TEXT) -> ActDocument:
    return ActDocument(
        units=[
            ActUnit(
                id="u-clause-1",
                kind=ActUnitKind.CLAUSE,
                number="1",
                text=text,
                page_from=3,
                path="/clauses/0",
            )
        ]
    )


def test_corpus_loads_v0_norms() -> None:
    corpus = NormCorpusCatalog().load()

    assert corpus.version == "v0"
    assert len(corpus.norms) == 4
    assert corpus.limitations
    assert corpus.norms[0].act_number == "61"


def test_retriever_finds_archival_coordination_norm() -> None:
    claim = ClaimExtractor().extract(_document())[0]

    matches = NormRetriever().retrieve(claim, _norms(), top_k=3)

    assert matches
    assert matches[0].norm.id == "N-61-5"
    assert any("соглас" in term for term in matches[0].matched_terms)


@pytest.mark.asyncio
async def test_heuristic_judge_confirms_coordination_conflict() -> None:
    claim = ClaimExtractor().extract(_document())[0]
    match = NormRetriever().retrieve(claim, _norms(), top_k=1)[0]
    candidate = ExternalConflictCandidate(
        id="EC-001",
        claim=claim,
        norm=match.norm,
        score=match.score,
        matched_terms=match.matched_terms,
    )

    verdict = await HeuristicExternalConflictJudge().judge(candidate)

    assert verdict.status is ExternalConflictVerdictStatus.CONFLICT
    assert verdict.conflict_type is ExternalConflictType.HIGHER_NORM_CONFLICT


@pytest.mark.asyncio
async def test_use_case_returns_external_finding() -> None:
    use_case = DetectExternalConflictsUseCase(
        extractor=ClaimExtractor(),
        retriever=NormRetriever(),
        judge=HeuristicExternalConflictJudge(),
        fallback=HeuristicExternalConflictJudge(),
    )

    findings = await use_case.execute(_document(), _norms())

    assert len(findings) == 1
    finding = findings[0]
    assert finding.category is ReviewCategory.EXTERNAL_CONFLICT
    assert len(finding.evidence) == 2
    external = finding.evidence[1]
    assert external.act_number == "61"
    assert external.act_article == "п. 5"
    assert external.act_date == "2017-02-16"
    assert finding.requires_legal_review is True


@pytest.mark.asyncio
async def test_use_case_skips_norms_of_the_same_act() -> None:
    document = _document()
    document.metadata.registration_number = "61"

    use_case = DetectExternalConflictsUseCase(
        extractor=ClaimExtractor(),
        retriever=NormRetriever(),
        judge=HeuristicExternalConflictJudge(),
        fallback=HeuristicExternalConflictJudge(),
    )

    assert await use_case.execute(document, _norms()) == []


@pytest.mark.asyncio
async def test_use_case_skips_no_conflict_verdict() -> None:
    class _NoConflictJudge:
        async def judge(self, candidate):
            from docflow_agent.schemas.review.external_conflict_verdict import (
                ExternalConflictVerdict,
            )

            return ExternalConflictVerdict(
                status=ExternalConflictVerdictStatus.NO_CONFLICT,
                explanation="Нет конфликта.",
                confidence=0.9,
            )

    use_case = DetectExternalConflictsUseCase(
        extractor=ClaimExtractor(),
        retriever=NormRetriever(),
        judge=_NoConflictJudge(),
        fallback=HeuristicExternalConflictJudge(),
    )

    assert await use_case.execute(_document(), _norms()) == []


@pytest.mark.asyncio
async def test_use_case_falls_back_when_llm_fails() -> None:
    class _FailingJudge:
        async def judge(self, candidate):
            raise LLMError("LLM недоступна")

    use_case = DetectExternalConflictsUseCase(
        extractor=ClaimExtractor(),
        retriever=NormRetriever(),
        judge=_FailingJudge(),
        fallback=HeuristicExternalConflictJudge(),
    )

    findings = await use_case.execute(_document(), _norms())

    assert len(findings) == 1


@pytest.mark.asyncio
async def test_llm_judge_parses_verdict() -> None:
    class _FakeClient:
        async def complete_json(self, *, system_prompt, user_prompt):
            return {
                "status": "conflict",
                "conflict_type": "competence_conflict",
                "severity": "critical",
                "explanation": "Требуется проверка компетенции.",
                "recommendation": "Передать юристу.",
                "confidence": 0.88,
            }

    claim = ClaimExtractor().extract(_document())[0]
    match = NormRetriever().retrieve(claim, _norms(), top_k=1)[0]
    candidate = ExternalConflictCandidate(
        id="EC-001",
        claim=claim,
        norm=match.norm,
        score=match.score,
        matched_terms=match.matched_terms,
    )

    verdict = await LLMExternalConflictJudge(_FakeClient()).judge(candidate)

    assert verdict.status is ExternalConflictVerdictStatus.CONFLICT
    assert verdict.conflict_type is ExternalConflictType.COMPETENCE_CONFLICT
    assert verdict.confidence == 0.88


def test_prompt_contains_norm_and_guardrails() -> None:
    claim = ClaimExtractor().extract(_document())[0]
    match = NormRetriever().retrieve(claim, _norms(), top_k=1)[0]
    candidate = ExternalConflictCandidate(
        id="EC-001",
        claim=claim,
        norm=match.norm,
        score=match.score,
        matched_terms=match.matched_terms,
    )

    prompt = build_external_conflict_prompt(candidate)

    assert "без согласования" in prompt
    assert "по согласованию" in prompt
    assert "не используй знания вне этих двух текстов" in EXTERNAL_CONFLICT_SYSTEM_PROMPT
