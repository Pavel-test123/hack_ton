from docflow_agent.domain.drafts.draft_completer import DraftCompleter
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_document import DraftDocument
from docflow_agent.schemas.drafts.draft_type import DraftType


def _empty_document() -> DraftDocument:
    template = DraftTemplateCatalog().get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": None,
            "preamble": None,
            "legal_bases": [],
            "clauses": [],
        }
    )
    return DraftDocument.model_validate(template)


def test_completer_fills_neutral_official_structure() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)

    result = DraftCompleter().apply(_empty_document(), profile=profile)

    assert result.title is not None
    assert result.title.startswith("О ")
    assert result.preamble is not None
    assert "действующим законодательством" in result.preamble
    assert len(result.clauses) >= 3
    texts = " ".join(clause.text or "" for clause in result.clauses)
    assert "вступает в силу" in texts
    assert "Контроль за исполнением" in texts
    assert result.signature_block.position == "Губернатор Калининградской области"
    assert result.executor.department == "Правительство Калининградской области"
    assert result.legal_bases == []
    assert any(
        flag.code == "NEUTRAL_BOILERPLATE_USED" for flag in result.review_flags
    )
    missing = {item.path for item in result.missing_fields}
    assert "/title" not in missing
    assert "/clauses" not in missing
    assert "/signature_block" not in missing
    assert "/executor" not in missing


def test_completer_keeps_existing_content_and_adds_missing_clauses() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О порядке предоставления субсидий",
            "preamble": "В соответствии с Бюджетным кодексом Российской Федерации",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить порядок предоставления субсидий.",
                }
            ],
            "signature_block": {
                "position": "Губернатор Калининградской области",
                "name": "И.И. Иванов",
            },
            "executor": {
                "full_name": "Петров Пётр Петрович",
                "phone": "+7 (4012) 00-00-00",
                "department": "Министерство финансов",
            },
        }
    )
    document = DraftDocument.model_validate(template)

    result = DraftCompleter().apply(document, profile=profile)

    assert result.title == "О порядке предоставления субсидий"
    assert result.preamble == (
        "В соответствии с Бюджетным кодексом Российской Федерации"
    )
    assert result.clauses[0].text == "Утвердить порядок предоставления субсидий."
    texts = " ".join(clause.text or "" for clause in result.clauses)
    assert "вступает в силу" in texts
    assert "Контроль за исполнением" in texts
    assert result.signature_block.name == "И.И. Иванов"
    assert result.executor.full_name == "Петров Пётр Петрович"
    assert result.executor.department == "Министерство финансов"


def test_completer_builds_main_clause_from_title() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О порядке предоставления субсидий",
            "clauses": [],
        }
    )
    document = DraftDocument.model_validate(template)

    result = DraftCompleter().apply(document, profile=profile)

    assert result.clauses[0].text == "Утвердить порядок предоставления субсидий."


def test_completer_adds_validity_and_publication_clauses() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_ORDER)
    template = catalog.get_template(DraftType.GOVERNMENT_ORDER)
    template.update(
        {
            "title": "О мерах по реализации отдельных положений",
            "validity_term": "до 31.12.2027",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "Утвердить план мероприятий по реализации.",
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)

    result = DraftCompleter().apply(document, profile=profile)

    texts = " ".join(clause.text or "" for clause in result.clauses)
    assert "действует до 31.12.2027" in texts
    assert "подлежит официальному опубликованию" in texts
    assert any(clause.section == "conclusion" for clause in result.clauses)


def test_completer_does_not_duplicate_existing_validity_clause() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    template = catalog.get_template(DraftType.GOVERNMENT_RESOLUTION)
    template.update(
        {
            "title": "О регулировании выгула домашних собак",
            "validity_term": "до 31.12.2027",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": (
                        "Установить срок действия настоящего постановления "
                        "до 31.12.2027."
                    ),
                }
            ],
        }
    )
    document = DraftDocument.model_validate(template)

    result = DraftCompleter().apply(document, profile=profile)

    validity_clauses = [
        clause
        for clause in result.clauses
        if "31.12.2027" in (clause.text or "")
    ]
    assert len(validity_clauses) == 1
