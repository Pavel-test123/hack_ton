from docflow_agent.domain.drafts.legal_basis_validator import LegalBasisValidator
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_document import DraftDocument
from docflow_agent.schemas.drafts.draft_type import DraftType
from docflow_agent.schemas.drafts.legal_context import LegalContext
from docflow_agent.schemas.drafts.legal_reference import LegalReference
from docflow_agent.schemas.drafts.legal_reference_check import LegalReferenceCheck
from docflow_agent.schemas.drafts.legal_reference_status import LegalReferenceStatus
from docflow_agent.schemas.drafts.registry_act import RegistryAct
from docflow_agent.schemas.drafts.registry_match_type import RegistryMatchType


def _document() -> DraftDocument:
    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О защите информации",
            "legal_bases": [
                {
                    "kind": "Федеральный закон",
                    "number": "149-ФЗ",
                    "title": "Об информации",
                }
            ],
        }
    )
    return DraftDocument.model_validate(template)


def _act() -> RegistryAct:
    return RegistryAct(
        id="registry:Федеральный закон:149-ФЗ:2006-07-27",
        title="Об информации, информационных технологиях и о защите информации",
        act_type="Федеральный закон",
        number="149-ФЗ",
        date="2006-07-27",
        issuer="Государственная Дума",
        status="active",
        source_url="https://publication.pravo.gov.ru/",
        match_type=RegistryMatchType.REGISTRY,
        score=1.0,
    )


def test_validator_enriches_verified_legal_basis() -> None:
    context = LegalContext(
        references=[
            LegalReferenceCheck(
                reference=LegalReference(
                    act_type="Федеральный закон",
                    number="149-ФЗ",
                ),
                status=LegalReferenceStatus.FOUND,
                matched_act=_act(),
            )
        ]
    )

    result = LegalBasisValidator().apply(_document(), context)

    assert result.legal_context is not None
    assert result.legal_bases[0].title == _act().title
    assert result.legal_bases[0].source_url == _act().source_url
    assert any(
        fact.verification == "registry" for fact in result.source_facts
    )
    assert any(
        flag.code == "LEGAL_REVIEW_REQUIRED" for flag in result.review_flags
    )


def test_validator_flags_missing_legal_basis() -> None:
    context = LegalContext(
        references=[
            LegalReferenceCheck(
                reference=LegalReference(raw="Несуществующий закон", number="999"),
                status=LegalReferenceStatus.NOT_FOUND,
            )
        ]
    )

    result = LegalBasisValidator().apply(_document(), context)

    assert any(
        flag.code == "LEGAL_BASIS_NOT_FOUND" for flag in result.review_flags
    )
    assert any(item.path == "/legal_bases" for item in result.missing_fields)


def _document_with_bases(bases: list[dict]) -> DraftDocument:
    template = DraftTemplateCatalog().get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О защите информации",
            "legal_bases": bases,
        }
    )
    return DraftDocument.model_validate(template)


def test_unverified_user_basis_is_dropped_and_flagged() -> None:
    document = _document_with_bases([{"title": "Придумай Сам"}])
    context = LegalContext(
        references=[
            LegalReferenceCheck(
                reference=LegalReference(raw="Придумай Сам"),
                status=LegalReferenceStatus.NOT_FOUND,
            )
        ]
    )

    result = LegalBasisValidator().apply(document, context)

    assert result.legal_bases == []
    codes = {flag.code for flag in result.review_flags}
    assert "LEGAL_BASIS_UNVERIFIED" in codes
    assert "NO_VERIFIED_LEGAL_BASIS" in codes
    assert any(item.path == "/legal_bases" for item in result.missing_fields)


def test_exact_found_act_is_added_when_llm_omits_bases() -> None:
    document = _document_with_bases([])
    context = LegalContext(
        references=[
            LegalReferenceCheck(
                reference=LegalReference(
                    act_type="Федеральный закон",
                    number="149-ФЗ",
                ),
                status=LegalReferenceStatus.FOUND,
                matched_act=_act(),
            )
        ]
    )

    result = LegalBasisValidator().apply(document, context)

    assert len(result.legal_bases) == 1
    assert result.legal_bases[0].number == "149-ФЗ"
    assert result.legal_bases[0].verification == "registry"
    assert result.legal_bases[0].source_url == _act().source_url
    assert not any(
        item.path == "/legal_bases" for item in result.missing_fields
    )


def test_exact_match_wins_over_semantic_duplicate() -> None:
    exact = _act()
    semantic_duplicate = exact.model_copy(
        update={
            "match_type": RegistryMatchType.SEMANTIC,
            "score": 0.8,
        }
    )
    context = LegalContext(
        references=[
            LegalReferenceCheck(
                reference=LegalReference(number="149-ФЗ"),
                status=LegalReferenceStatus.FOUND,
                matched_act=exact,
            )
        ],
        similar_acts=[semantic_duplicate],
    )

    result = LegalBasisValidator().apply(_document(), context)

    assert result.legal_bases[0].verification == "registry"
    assert all(
        flag.code != "LEGAL_BASIS_SIMILAR_FOUND" for flag in result.review_flags
    )


def test_numeric_only_basis_is_matched_by_number() -> None:
    document = _document_with_bases([{"number": "149-ФЗ"}])
    context = LegalContext(
        references=[
            LegalReferenceCheck(
                reference=LegalReference(number="149-ФЗ"),
                status=LegalReferenceStatus.FOUND,
                matched_act=_act(),
            )
        ]
    )

    result = LegalBasisValidator().apply(document, context)

    assert len(result.legal_bases) == 1
    assert result.legal_bases[0].number == "149-ФЗ"
    assert result.legal_bases[0].title == _act().title
    assert result.legal_bases[0].verification == "registry"


def test_ai_suggested_basis_is_added_with_flag() -> None:
    ai_act = _act().model_copy(
        update={
            "match_type": RegistryMatchType.AI,
            "status": "ai_suggested",
            "score": 0.9,
        }
    )
    context = LegalContext(
        references=[
            LegalReferenceCheck(
                reference=LegalReference(number="149-ФЗ"),
                status=LegalReferenceStatus.AI_SUGGESTED,
                matched_act=ai_act,
                note="Предложено ИИ-контуром.",
            )
        ]
    )

    result = LegalBasisValidator().apply(_document_with_bases([]), context)

    assert len(result.legal_bases) == 1
    assert result.legal_bases[0].verification == "ai"
    assert any(
        flag.code == "LEGAL_BASIS_AI_SUGGESTED"
        for flag in result.review_flags
    )


