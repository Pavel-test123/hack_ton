from pathlib import Path

from docflow_agent.domain.review.claim_extractor import ClaimExtractor
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_unit import ActUnit
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.claim_modality import ClaimModality


def _fixture(name: str) -> ActDocument:
    path = Path(__file__).parent / "fixtures" / "review" / name
    return ActDocument.model_validate_json(path.read_text(encoding="utf-8"))


def _clause(document: ActDocument, number: str):
    return next(
        unit
        for unit in document.units
        if unit.kind is ActUnitKind.CLAUSE and unit.number == number
    )


def test_clean_fixture_extracts_normative_claims() -> None:
    claims = ClaimExtractor().extract(_fixture("act_document_clean.json"))

    assert len(claims) == 2
    assert claims[0].modality is ClaimModality.OBLIGATION
    assert claims[0].action == "установить"
    assert claims[1].modality is ClaimModality.OTHER
    assert "вступает в силу" in (claims[1].action or "")


def test_obligation_roles_and_deadline() -> None:
    document = _fixture("act_document_clean.json")
    _clause(document, "1").text = (
        "Правительство Калининградской области обязано предоставить отчёт "
        "в течение 30 дней."
    )

    claim = ClaimExtractor().extract(document)[0]

    assert claim.modality is ClaimModality.OBLIGATION
    assert "Правительство" in (claim.actor or "")
    assert "предоставить" in (claim.action or "")
    assert claim.deadline == "в течение 30 дней"
    assert claim.value == "30 дней"


def test_permission_claim() -> None:
    document = _fixture("act_document_clean.json")
    _clause(document, "1").text = (
        "Орган исполнительной власти вправе запрашивать документы."
    )

    claim = ClaimExtractor().extract(document)[0]

    assert claim.modality is ClaimModality.PERMISSION
    assert claim.actor == "Орган исполнительной власти"
    assert "запрашивать" in (claim.action or "")


def test_prohibition_claim() -> None:
    document = _fixture("act_document_clean.json")
    _clause(document, "1").text = "Запрещается размещать информацию без согласования."

    claim = ClaimExtractor().extract(document)[0]

    assert claim.modality is ClaimModality.PROHIBITION
    assert claim.actor is None
    assert "размещать" in (claim.object or "")


def test_definition_claim() -> None:
    document = _fixture("act_document_clean.json")
    _clause(document, "1").text = (
        "Под отчётом понимается документ, содержащий сведения об исполнении."
    )

    claim = ClaimExtractor().extract(document)[0]

    assert claim.modality is ClaimModality.DEFINITION
    assert "отчётом" in (claim.actor or "")


def test_condition_and_scope_are_extracted() -> None:
    document = _fixture("act_document_clean.json")
    _clause(document, "1").text = (
        "При наличии оснований орган вправе запрашивать документы "
        "в отношении подведомственных организаций."
    )

    claim = ClaimExtractor().extract(document)[0]

    assert claim.condition == "При наличии оснований"
    assert claim.scope == "в отношении подведомственных организаций"
    assert claim.modality is ClaimModality.PERMISSION


def test_multiple_sentences_give_multiple_claims() -> None:
    document = _fixture("act_document_clean.json")
    _clause(document, "1").text = (
        "Орган обязан подготовить отчёт. Отчёт предоставляется ежемесячно."
    )
    _clause(document, "2").text = ""

    claims = ClaimExtractor().extract(document)

    assert len(claims) == 2
    assert {claim.modality for claim in claims} == {ClaimModality.OBLIGATION}


def test_contradiction_fixture_extracts_deadline_claims() -> None:
    claims = ClaimExtractor().extract(
        _fixture("act_document_contradiction.json")
    )

    assert len(claims) == 4
    deadlines = [claim.deadline for claim in claims if claim.deadline]
    assert any("10 числа" in item for item in deadlines)
    assert any("5 числа" in item for item in deadlines)


def test_claim_keeps_unit_and_page_evidence() -> None:
    document = _fixture("act_document_clean.json")
    clause = _clause(document, "1")
    clause.text = "Орган обязан подготовить отчёт."

    claim = ClaimExtractor().extract(document)[0]

    assert claim.unit_id == clause.id
    assert claim.path == clause.path
    assert claim.page_from == clause.page_from
    assert claim.quote == "Орган обязан подготовить отчёт."


def test_header_and_title_do_not_produce_claims() -> None:
    document = ActDocument(
        units=[
            ActUnit(
                id="u-header",
                kind=ActUnitKind.HEADER,
                text="ПРАВИТЕЛЬСТВО КАЛИНИНГРАДСКОЙ ОБЛАСТИ",
                page_from=1,
                path="/header",
            ),
            ActUnit(
                id="u-title",
                kind=ActUnitKind.TITLE,
                text="Об установлении правил делопроизводства",
                page_from=1,
                path="/title",
            ),
        ]
    )

    assert ClaimExtractor().extract(document) == []


def test_duplicate_sentences_are_deduplicated() -> None:
    document = _fixture("act_document_clean.json")
    _clause(document, "1").text = (
        "Орган обязан подготовить отчёт. Орган обязан подготовить отчёт."
    )
    _clause(document, "2").text = ""

    assert len(ClaimExtractor().extract(document)) == 1
