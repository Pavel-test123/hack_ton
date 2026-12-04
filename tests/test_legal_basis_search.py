from docflow_agent.domain.drafts.legal_basis_search import LegalBasisSearch
from docflow_agent.infrastructure.rules.legal_basis_catalog import LegalBasisCatalog
from docflow_agent.schemas.drafts.legal_basis_candidate import LegalBasisCandidate
from docflow_agent.schemas.drafts.legal_context import LegalContext
from docflow_agent.schemas.drafts.legal_reference_status import LegalReferenceStatus
from docflow_agent.schemas.drafts.registry_act import RegistryAct
from docflow_agent.schemas.drafts.registry_match_type import RegistryMatchType


class FakeSearcher:
    def __init__(self, candidates: list[LegalBasisCandidate]) -> None:
        self._candidates = candidates

    async def search(self, *, text, known_acts=None, limit=6):
        return self._candidates


def _search(
    searcher=None,
    registry=None,
) -> LegalBasisSearch:
    return LegalBasisSearch(LegalBasisCatalog(), searcher, registry)


async def test_enriches_context_with_catalog_acts() -> None:
    result = await _search().enrich(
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


async def test_does_not_duplicate_act_already_found_in_database() -> None:
    existing = RegistryAct(
        id="document:personal-data",
        title="О персональных данных",
        act_type="Федеральный закон",
        number="152-ФЗ",
        date="2006-07-27",
        match_type=RegistryMatchType.REGISTRY,
    )
    context = LegalContext(similar_acts=[existing])

    result = await _search().enrich(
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


async def test_ai_candidate_is_verified_by_catalog() -> None:
    candidate = LegalBasisCandidate(
        act_type="Федеральный закон",
        number="498-ФЗ",
        date="2018-12-27",
        title=(
            "Об ответственном обращении с животными и о внесении изменений "
            "в отдельные законодательные акты Российской Федерации"
        ),
        confidence=0.95,
    )

    result = await _search(FakeSearcher([candidate])).enrich(
        LegalContext(),
        text="Регулирование выгула домашних собак",
    )

    found = [
        check
        for check in result.references
        if check.matched_act is not None
        and check.matched_act.number == "498-ФЗ"
    ]
    assert found
    assert any("ИИ-контуром" in (check.note or "") for check in found)


async def test_unverified_ai_candidate_is_added_as_ai_suggestion() -> None:
    candidate = LegalBasisCandidate(
        act_type="Федеральный закон",
        number="999-ФЗ",
        date="2020-01-01",
        title="О несуществующем предмете",
        confidence=0.9,
    )

    result = await _search(FakeSearcher([candidate])).enrich(
        LegalContext(),
        text="Регулирование выгула домашних собак",
    )

    ai_checks = [
        check
        for check in result.references
        if check.status is LegalReferenceStatus.AI_SUGGESTED
        and check.matched_act is not None
        and check.matched_act.number == "999-ФЗ"
    ]
    assert ai_checks
    assert "юридическая проверка" in (ai_checks[0].note or "").casefold()
    assert any("ИИ-предложения" in note for note in result.notes)


async def test_low_confidence_ai_candidate_is_not_added() -> None:
    candidate = LegalBasisCandidate(
        act_type="Федеральный закон",
        number="999-ФЗ",
        date="2020-01-01",
        title="О несуществующем предмете",
        confidence=0.3,
    )

    result = await _search(FakeSearcher([candidate])).enrich(
        LegalContext(),
        text="Регулирование выгула домашних собак",
    )

    assert all(
        check.matched_act is None or check.matched_act.number != "999-ФЗ"
        for check in result.references
    )
    assert any("не удалось подтвердить" in note for note in result.notes)

