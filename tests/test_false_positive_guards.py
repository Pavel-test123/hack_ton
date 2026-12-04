from datetime import date
from pathlib import Path

import pytest

from docflow_agent.domain.review.claim_extractor import ClaimExtractor
from docflow_agent.domain.review.contradiction_candidate_generator import (
    ContradictionCandidateGenerator,
)
from docflow_agent.domain.review.heuristic_contradiction_judge import (
    HeuristicContradictionJudge,
)
from docflow_agent.domain.review.heuristic_external_conflict_judge import (
    HeuristicExternalConflictJudge,
)
from docflow_agent.domain.review.lexical_checker import LexicalChecker
from docflow_agent.domain.review.structure_checker import StructureChecker
from docflow_agent.infrastructure.parsing.act_normalizer import ActDocumentNormalizer
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_unit import ActUnit
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.claim import Claim
from docflow_agent.schemas.review.claim_modality import ClaimModality
from docflow_agent.schemas.review.contradiction_candidate import ContradictionCandidate
from docflow_agent.schemas.review.contradiction_type import ContradictionType
from docflow_agent.schemas.review.contradiction_verdict_status import (
    ContradictionVerdictStatus,
)
from docflow_agent.schemas.review.external_conflict_candidate import (
    ExternalConflictCandidate,
)
from docflow_agent.schemas.review.external_conflict_verdict_status import (
    ExternalConflictVerdictStatus,
)
from docflow_agent.schemas.review.norm_record import NormRecord


def _fixture(name: str) -> ActDocument:
    path = Path(__file__).parent / "fixtures" / "review" / name
    return ActDocument.model_validate_json(path.read_text(encoding="utf-8"))


def _codes(document: ActDocument) -> set[str]:
    return {finding.type for finding in StructureChecker().check(document)}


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


def test_claims_without_roles_do_not_form_contradiction_candidate() -> None:
    claims = [
        _claim("C-001", "Срок составляет 30 дней.", value="30 дней"),
        _claim("C-002", "Срок составляет 5 дней.", value="5 дней"),
    ]

    assert ContradictionCandidateGenerator().generate(claims) == []


def test_different_objects_with_same_actor_and_action_are_not_conflict() -> None:
    claims = [
        _claim(
            "C-001",
            "Орган предоставляет отчёт ежеквартально.",
            actor="Орган",
            action="предоставляет",
            object_text="отчёт",
            deadline="ежеквартально",
            modality=ClaimModality.OBLIGATION,
        ),
        _claim(
            "C-002",
            "Орган предоставляет сведения ежегодно.",
            actor="Орган",
            action="предоставляет",
            object_text="сведения",
            deadline="ежегодно",
            modality=ClaimModality.OBLIGATION,
        ),
    ]

    assert ContradictionCandidateGenerator().generate(claims) == []


@pytest.mark.asyncio
async def test_heuristic_judge_rejects_candidate_without_roles() -> None:
    candidate = ContradictionCandidate(
        id="CC-001",
        claim_a=_claim("C-001", "Срок составляет 30 дней.", value="30 дней"),
        claim_b=_claim("C-002", "Срок составляет 5 дней.", value="5 дней"),
        types=[ContradictionType.VALUE_CONFLICT],
        reasons=["Разные значения."],
        score=0.9,
    )

    verdict = await HeuristicContradictionJudge().judge(candidate)

    assert verdict.status is ContradictionVerdictStatus.UNKNOWN


def _document_with_chapters(
    first_numbers: list[str],
    second_numbers: list[str],
) -> ActDocument:
    units = [
        ActUnit(
            id="chapter-1",
            kind=ActUnitKind.CHAPTER,
            number="1",
            text="Глава 1. Общие положения",
            path="/chapters/0",
        ),
        ActUnit(
            id="chapter-2",
            kind=ActUnitKind.CHAPTER,
            number="2",
            text="Глава 2. Заключительные положения",
            path="/chapters/1",
        ),
    ]
    for index, number in enumerate(first_numbers):
        units.append(
            ActUnit(
                id=f"clause-1-{number}",
                kind=ActUnitKind.CLAUSE,
                number=number,
                text=f"Пункт {number}.",
                parent_id="chapter-1",
                path=f"/chapters/0/clauses/{index}",
            )
        )
    for index, number in enumerate(second_numbers):
        units.append(
            ActUnit(
                id=f"clause-2-{number}",
                kind=ActUnitKind.CLAUSE,
                number=number,
                text=f"Пункт {number}.",
                parent_id="chapter-2",
                path=f"/chapters/1/clauses/{index}",
            )
        )
    return ActDocument(
        document_type="government_resolution",
        metadata={"title": "Об утверждении правил", "place": "Калининград"},
        units=units,
    )


def test_numbering_restart_per_chapter_has_no_duplicate_or_gap() -> None:
    document = _document_with_chapters(["1", "2"], ["1", "2"])

    codes = _codes(document)

    assert "CLAUSE_NUMBER_DUPLICATE" not in codes
    assert "CLAUSE_NUMBER_GAP" not in codes


def test_missing_leading_number_is_not_reported_as_gap() -> None:
    document = _fixture("act_document_clean.json")
    clause = next(
        unit
        for unit in document.units
        if unit.kind is ActUnitKind.CLAUSE and unit.number == "1"
    )
    clause.number = "2"
    other = next(
        unit
        for unit in document.units
        if unit.kind is ActUnitKind.CLAUSE and unit.number == "2"
    )
    other.number = "3"

    assert "CLAUSE_NUMBER_GAP" not in _codes(document)


def test_continuous_numbering_across_chapters_has_no_gap() -> None:
    document = _document_with_chapters(["1", "2"], ["3", "4"])

    codes = _codes(document)

    assert "CLAUSE_NUMBER_DUPLICATE" not in codes
    assert "CLAUSE_NUMBER_GAP" not in codes


def test_nested_numbered_list_does_not_duplicate_clause() -> None:
    pages = [
        "\n".join(
            [
                "ПОСТАНОВЛЕНИЕ",
                "от 3 декабря 2026 г. № 12-п",
                "Об утверждении правил",
                "1. Утвердить перечень:",
                "1. Первое мероприятие;",
                "2. Контроль возложить на министерство.",
            ]
        )
    ]

    document = ActDocumentNormalizer().normalize(pages)

    clauses = [
        unit for unit in document.units if unit.kind is ActUnitKind.CLAUSE
    ]
    assert [unit.number for unit in clauses] == ["1", "2"]
    assert "CLAUSE_NUMBER_DUPLICATE" not in _codes(document)


def test_subclause_finds_parent_by_number_when_parent_id_missing() -> None:
    document = ActDocument(
        document_type="government_resolution",
        metadata={"title": "Об утверждении правил", "place": "Калининград"},
        units=[
            ActUnit(
                id="chapter-1",
                kind=ActUnitKind.CHAPTER,
                number="1",
                text="Глава 1. Общие положения",
                path="/chapters/0",
            ),
            ActUnit(
                id="subclause-1-1",
                kind=ActUnitKind.SUBCLAUSE,
                number="1.1",
                text="Первое требование.",
                path="/subclauses/0",
            ),
        ],
    )

    assert "SUBCLAUSE_WITHOUT_PARENT" not in _codes(document)


def test_external_attachment_reference_is_not_flagged() -> None:
    document = _fixture("act_document_clean.json")
    document.attachments = []
    clause = next(
        unit
        for unit in document.units
        if unit.kind is ActUnitKind.CLAUSE and unit.number == "1"
    )
    clause.text = "В соответствии с приложением к Соглашению о взаимодействии."

    assert "ATTACHMENT_MISSING" not in _codes(document)


def test_internal_reference_to_annex_is_not_flagged() -> None:
    document = _fixture("act_document_clean.json")
    annex_clause = ActUnit(
        id="annex-clause-3",
        kind=ActUnitKind.CLAUSE,
        number="3",
        text="Пункт 3 Порядка.",
        path="/attachments/0/clauses/0",
    )
    document.units.append(annex_clause)
    clause = next(
        unit
        for unit in document.units
        if unit.kind is ActUnitKind.CLAUSE and unit.number == "1"
    )
    clause.text = (
        "Установить порядок в соответствии с пунктом 3 настоящего Порядка."
    )

    assert "INTERNAL_REFERENCE_MISSING" not in _codes(document)


def test_reference_date_from_title_is_not_act_date() -> None:
    pages = [
        "\n".join(
            [
                "ПОСТАНОВЛЕНИЕ",
                "Об утверждении изменений в постановление от 1 января 2020 г. № 5",
                "В соответствии с Федеральным законом от 27 июля 2006 года № 149-ФЗ",
                "Правительство Калининградской области постановляет:",
                "1. Утвердить изменения.",
            ]
        )
    ]

    document = ActDocumentNormalizer().normalize(pages)

    assert document.metadata.document_date is None


def test_quotes_split_between_units_are_not_flagged() -> None:
    document = ActDocument(
        units=[
            ActUnit(
                id="u-1",
                kind=ActUnitKind.PARAGRAPH,
                text="«Начало цитаты",
                path="/paragraphs/0",
            ),
            ActUnit(
                id="u-2",
                kind=ActUnitKind.PARAGRAPH,
                text="продолжение цитаты».",
                path="/paragraphs/1",
            ),
        ]
    )

    findings = LexicalChecker().check(document)

    assert not any(item.type == "QUOTES_UNBALANCED" for item in findings)


def test_rf_with_genitive_full_form_is_not_flagged() -> None:
    document = ActDocument(
        units=[
            ActUnit(
                id="u-preamble",
                kind=ActUnitKind.PREAMBLE,
                text="В соответствии с законодательством Российской Федерации",
                path="/preamble",
            ),
            ActUnit(
                id="u-clause",
                kind=ActUnitKind.CLAUSE,
                number="1",
                text="РФ устанавливает требования к документу.",
                path="/clauses/0",
            ),
        ]
    )

    findings = LexicalChecker().check(document)

    assert not any(
        item.type == "ABBREVIATION_WITHOUT_DEFINITION" for item in findings
    )


@pytest.mark.asyncio
async def test_external_judge_ignores_low_relevance_temporal_noise() -> None:
    candidate = ExternalConflictCandidate(
        id="EC-001",
        claim=_claim(
            "C-001",
            "Постановление вступает в силу с 1 марта 2027 года.",
            action="вступает в силу",
            deadline="с 1 марта 2027 года",
        ),
        norm=NormRecord(
            id="N-001",
            act_type="Постановление",
            act_number="1",
            act_date=date(2020, 1, 1),
            act_title="О правилах",
            article="п. 1",
            text="Акт вступает в силу с 1 апреля 2020 года.",
        ),
        score=0.1,
        matched_terms=["вступает"],
    )

    verdict = await HeuristicExternalConflictJudge().judge(candidate)

    assert verdict.status is ExternalConflictVerdictStatus.UNKNOWN


def test_claim_extractor_still_finds_real_contradiction_fixture() -> None:
    document = _fixture("act_document_contradiction.json")
    claims = ClaimExtractor().extract(document)
    candidates = ContradictionCandidateGenerator().generate(claims)
    types = {item for candidate in candidates for item in candidate.types}

    assert ContradictionType.PERIODICITY_CONFLICT in types
    assert ContradictionType.DATE_CONFLICT in types
