from docflow_agent.domain.drafts.legal_basis_search import LegalBasisSearch
from docflow_agent.infrastructure.rules.legal_basis_catalog import LegalBasisCatalog
from docflow_agent.schemas.drafts.legal_context import LegalContext
from docflow_agent.schemas.drafts.legal_reference_status import LegalReferenceStatus
from docflow_agent.schemas.drafts.registry_act import RegistryAct
from docflow_agent.schemas.drafts.registry_match_type import RegistryMatchType


def _search() -> LegalBasisSearch:
    return LegalBasisSearch(LegalBasisCatalog())


def test_enriches_context_with_catalog_acts() -> None:
    result = _search().enrich(
        LegalContext(),
        text="Обработка персональных данных оператором",
    )

    found = [
        check
        for check in result.references
        if check.status is LegalReferenceStatus.FOUND
        and check.matched_act is not None
    ]
    assert any(check.matched_act.number == "152-ФЗ" for check in found)
    assert result.notes


def test_does_not_duplicate_act_already_found_in_database() -> None:
    existing = RegistryAct(
        id="document:personal-data",
        title="О персональных данных",
        act_type="Федеральный закон",
        number="152-ФЗ",
        date="2006-07-27",
        match_type=RegistryMatchType.REGISTRY,
    )
    context = LegalContext(similar_acts=[existing])

    result = _search().enrich(
        context,
        text="Обработка персональных данных",
    )

    catalog_checks = [
        check
        for check in result.references
        if check.matched_act is not None
        and check.matched_act.id.startswith("catalog:152")
    ]
    assert catalog_checks == []
