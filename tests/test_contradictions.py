from pathlib import Path

import pytest

from docflow_agent.core.exceptions.llm_error import LLMError
from docflow_agent.domain.review.claim_extractor import ClaimExtractor
from docflow_agent.domain.review.contradiction_candidate_generator import (
    ContradictionCandidateGenerator,
)
from docflow_agent.domain.review.heuristic_contradiction_judge import (
    HeuristicContradictionJudge,
)
from docflow_agent.domain.use_cases.detect_contradictions import (
    DetectContradictionsUseCase,
)
from docflow_agent.infrastructure.llm.contradiction_judge import LLMContradictionJudge
from docflow_agent.infrastructure.llm.prompts.contradiction import (
    CONTRADICTION_SYSTEM_PROMPT,
    build_contradiction_prompt,
)
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.claim import Claim
from docflow_agent.schemas.review.claim_modality import ClaimModality
from docflow_agent.schemas.review.contradiction_candidate import ContradictionCandidate
from docflow_agent.schemas.review.contradiction_type import ContradictionType
from docflow_agent.schemas.review.contradiction_verdict_status import (
    ContradictionVerdictStatus,
)
from docflow_agent.schemas.review.finding_severity import FindingSeverity
from docflow_agent.schemas.review.review_category import ReviewCategory


def _fixture(name: str) -> ActDocument:
    path = Path(__file__).parent / "fixtures" / "review" / name
    return ActDocument.model_validate_json(path.read_text(encoding="utf-8"))


def _claim(
    claim_id: str,
    quote: str,
    *,
    actor: str | None = None,
    action: str | None = None,
    object_text: str | None = None,
    deadline: str | None = None,
    value: str | None = None,
    modality: ClaimModality = ClaimModality.OTHER,
) -> Claim:
    return Claim(
        id=claim_id,
        quote=quote,
        actor=actor,
        action=action,
        object=object_text,
        deadline=deadline,
        value=value,
        modality=modality,
        page_from=1,
        path=f"/clauses/{claim_id}",
    )


def test_generator_finds_periodicity_conflict() -> None:
    claims = [
        _claim(
            "C-001",
            "Отчёт предоставляется ежеквартально в срок до 10 числа месяца.",
            actor="Отчёт",
            action="предоставляется",
            object_text="отчёт ежеквартально",
            deadline="до 10 числа месяца",
            modality=ClaimModality.OBLIGATION,
        ),
        _claim(
            "C-002",
            "Отчёт предоставляется ежемесячно в срок до 5 числа месяца.",
            actor="Отчёт",
            action="предоставляется",
            object_text="отчёт ежемесячно",
            deadline="до 5 числа месяца",
            modality=ClaimModality.OBLIGATION,
        ),
    ]

    candidates = ContradictionCandidateGenerator().generate(claims)

    assert len(candidates) == 1
    assert ContradictionType.PERIODICITY_CONFLICT in candidates[0].types


def test_generator_finds_date_conflict() -> None:
    claims = [
        _claim(
            "C-001",
            "Постановление вступает в силу с 1 марта 2027 года.",
            actor="Постановление",
            action="вступает в силу",
            deadline="с 1 марта 2027 года",
        ),
        _claim(
            "C-002",
            "Постановление вступает в силу с 1 апреля 2027 года.",
            actor="Постановление",
            action="вступает в силу",
            deadline="с 1 апреля 2027 года",
        ),
    ]

    candidates = ContradictionCandidateGenerator().generate(claims)

    assert len(candidates) == 1
    assert ContradictionType.DATE_CONFLICT in candidates[0].types


def test_generator_finds_value_and_modality_conflicts() -> None:
    value_claims = [
        _claim(
            "C-001",
            "Срок устанавливается 30 дней.",
            actor="Срок",
            action="устанавливается",
            object_text="срок",
            value="30 дней",
        ),
        _claim(
            "C-002",
            "Срок устанавливается 5 дней.",
            actor="Срок",
            action="устанавливается",
            object_text="срок",
            value="5 дней",
        ),
    ]
    modality_claims = [
        _claim(
            "C-003",
            "Орган предоставляет отчёт.",
            actor="Орган",
            action="предоставляет",
            object_text="отчёт",
            modality=ClaimModality.OBLIGATION,
        ),
        _claim(
            "C-004",
            "Орган не вправе предоставлять отчёт.",
            actor="Орган",
            action="предоставляет",
            object_text="отчёт",
            modality=ClaimModality.PROHIBITION,
        ),
    ]

    value_candidates = ContradictionCandidateGenerator().generate(value_claims)
    modality_candidates = ContradictionCandidateGenerator().generate(
        modality_claims
    )

    assert ContradictionType.VALUE_CONFLICT in value_candidates[0].types
    assert ContradictionType.MODALITY_CONFLICT in modality_candidates[0].types


def test_unrelated_claims_do_not_form_candidate() -> None:
    claims = [
        _claim(
            "C-001",
            "Орган утверждает правила.",
            actor="Орган",
            action="утверждает",
            object_text="правила",
        ),
        _claim(
            "C-002",
            "Министерство разрабатывает бюджет.",
            actor="Министерство",
            action="разрабатывает",
            object_text="бюджет",
        ),
    ]

    assert ContradictionCandidateGenerator().generate(claims) == []


def test_fixture_has_periodicity_and_date_candidates() -> None:
    document = _fixture("act_document_contradiction.json")
    claims = ClaimExtractor().extract(document)

    candidates = ContradictionCandidateGenerator().generate(claims)
    types = {item for candidate in candidates for item in candidate.types}

    assert ContradictionType.PERIODICITY_CONFLICT in types
    assert ContradictionType.DATE_CONFLICT in types


@pytest.mark.asyncio
async def test_heuristic_judge_confirms_date_conflict() -> None:
    claims = [
        _claim(
            "C-001",
            "Постановление вступает в силу с 1 марта 2027 года.",
            actor="Постановление",
            action="вступает в силу",
            deadline="с 1 марта 2027 года",
        ),
        _claim(
            "C-002",
            "Постановление вступает в силу с 1 апреля 2027 года.",
            actor="Постановление",
            action="вступает в силу",
            deadline="с 1 апреля 2027 года",
        ),
    ]
    candidate = ContradictionCandidateGenerator().generate(claims)[0]

    verdict = await HeuristicContradictionJudge().judge(candidate)

    assert verdict.status is ContradictionVerdictStatus.CONTRADICTION
    assert verdict.contradiction_type is ContradictionType.DATE_CONFLICT
    assert verdict.severity is FindingSeverity.CRITICAL
    assert "1 марта" in verdict.explanation


@pytest.mark.asyncio
async def test_use_case_returns_two_quote_findings() -> None:
    document = _fixture("act_document_contradiction.json")
    use_case = DetectContradictionsUseCase(
        extractor=ClaimExtractor(),
        generator=ContradictionCandidateGenerator(),
        judge=HeuristicContradictionJudge(),
        fallback=HeuristicContradictionJudge(),
    )

    findings = await use_case.execute(document)

    assert len(findings) == 2
    for finding in findings:
        assert finding.category is ReviewCategory.INTERNAL_CONTRADICTION
        assert len(finding.evidence) == 2
        assert all(item.quote for item in finding.evidence)
        assert finding.requires_legal_review is True


@pytest.mark.asyncio
async def test_use_case_falls_back_when_llm_fails() -> None:
    class _FailingJudge:
        async def judge(self, candidate):
            raise LLMError("LLM недоступна")

    document = _fixture("act_document_contradiction.json")
    use_case = DetectContradictionsUseCase(
        extractor=ClaimExtractor(),
        generator=ContradictionCandidateGenerator(),
        judge=_FailingJudge(),
        fallback=HeuristicContradictionJudge(),
    )

    findings = await use_case.execute(document)

    assert len(findings) == 2


@pytest.mark.asyncio
async def test_llm_judge_parses_verdict() -> None:
    class _FakeClient:
        async def complete_json(self, *, system_prompt, user_prompt):
            return {
                "status": "contradiction",
                "contradiction_type": "date_conflict",
                "severity": "critical",
                "explanation": "Даты вступления в силу различаются.",
                "recommendation": "Оставить одну дату.",
                "confidence": 0.91,
            }

    candidate = ContradictionCandidate(
        id="CC-001",
        claim_a=_claim("C-001", "Первая цитата.", action="вступает в силу"),
        claim_b=_claim("C-002", "Вторая цитата.", action="вступает в силу"),
        types=[ContradictionType.DATE_CONFLICT],
        reasons=["Разные даты."],
        score=0.9,
    )

    verdict = await LLMContradictionJudge(_FakeClient()).judge(candidate)

    assert verdict.status is ContradictionVerdictStatus.CONTRADICTION
    assert verdict.confidence == 0.91


def test_prompt_contains_claims_and_guardrails() -> None:
    candidate = ContradictionCandidate(
        id="CC-001",
        claim_a=_claim("C-001", "Первая цитата."),
        claim_b=_claim("C-002", "Вторая цитата."),
        types=[ContradictionType.DATE_CONFLICT],
        reasons=["Разные даты."],
        score=0.9,
    )

    prompt = build_contradiction_prompt(candidate)

    assert "Первая цитата." in prompt
    assert "Вторая цитата." in prompt
    assert "не используй знания вне двух утверждений" in CONTRADICTION_SYSTEM_PROMPT
