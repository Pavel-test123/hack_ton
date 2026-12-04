from docflow_agent.infrastructure.rules.legal_basis_catalog import LegalBasisCatalog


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
