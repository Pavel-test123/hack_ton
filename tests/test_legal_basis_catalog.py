from docflow_agent.infrastructure.llm.prompts.legal_basis_search import (
    build_legal_basis_search_prompt,
)
from docflow_agent.infrastructure.rules.legal_basis_catalog import LegalBasisCatalog
from docflow_agent.schemas.drafts.registry_act import RegistryAct


def test_catalog_has_expanded_kaliningrad_corpus() -> None:
    catalog = LegalBasisCatalog()

    assert catalog.count() >= 100


def test_catalog_finds_regional_budget_law() -> None:
    catalog = LegalBasisCatalog()

    acts = catalog.search("бюджет Калининградской области на 2026 год")

    numbers = [act.number for act in acts]
    assert "496" in numbers or "399" in numbers


def test_catalog_finds_municipal_budget() -> None:
    catalog = LegalBasisCatalog()

    acts = catalog.search(
        "бюджет городского округа «Город Калининград» на 2026 год"
    )

    numbers = [act.number for act in acts]
    assert {"278", "248", "85"} & set(numbers)


def test_catalog_finds_municipal_tax_act() -> None:
    catalog = LegalBasisCatalog()

    acts = catalog.search("земельный налог на территории Калининграда")

    numbers = [act.number for act in acts]
    assert "220" in numbers


def test_prompt_stays_bounded_with_large_catalog() -> None:
    known_acts = [
        RegistryAct(
            id=f"act-{index}",
            title=f"Тестовый акт {index}",
            number=f"{index}-ФЗ",
            date="2026-01-01",
        )
        for index in range(119)
    ]

    prompt = build_legal_basis_search_prompt(
        text="Описание проекта акта " * 2000,
        known_acts=known_acts,
    )

    assert len(prompt) < 40_000
    assert prompt.count('"number"') == 20


def test_catalog_finds_personal_data_law() -> None:
    catalog = LegalBasisCatalog()

    acts = catalog.search(
        "Обработка персональных данных в информационных системах"
    )

    numbers = [act.number for act in acts]
    assert "152-ФЗ" in numbers


def test_catalog_matches_explicit_law_number() -> None:
    catalog = LegalBasisCatalog()

    acts = catalog.search("Подготовить проект согласно 152-ФЗ")

    assert acts
    assert acts[0].number == "152-ФЗ"


def test_catalog_handles_inflected_keyword_forms() -> None:
    catalog = LegalBasisCatalog()

    acts = catalog.search(
        "Об утверждении порядка обработки персональных данных "
        "в государственных информационных системах региона"
    )

    numbers = [act.number for act in acts]
    assert "152-ФЗ" in numbers


def test_catalog_finds_document_management_act() -> None:
    catalog = LegalBasisCatalog()

    acts = catalog.search(
        "Инструкция по делопроизводству в исполнительных органах"
    )

    numbers = [act.number for act in acts]
    assert "58-у" in numbers or "61" in numbers


def test_catalog_ignores_nonsense() -> None:
    catalog = LegalBasisCatalog()

    assert catalog.search("придумай сам") == []


def test_catalog_finds_drug_plants_resolution() -> None:
    catalog = LegalBasisCatalog()

    acts = catalog.search(
        "культивирование наркосодержащих растений, статья 231 УК РФ"
    )

    numbers = [act.number for act in acts]
    assert "934" in numbers


def test_catalog_finds_animal_walking_laws() -> None:
    catalog = LegalBasisCatalog()

    acts = catalog.search(
        "О регулировании выгула домашних собак на территориях парков "
        "и иных общественных территориях Калининградской области"
    )

    numbers = [act.number for act in acts]
    assert "498-ФЗ" in numbers
    assert "184" in numbers
