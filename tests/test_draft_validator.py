from docflow_agent.domain.drafts.draft_validator import DraftValidator
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_create_request import DraftCreateRequest
from docflow_agent.schemas.drafts.draft_document import DraftDocument
from docflow_agent.schemas.drafts.draft_type import DraftType


def _template_document() -> DraftDocument:
    catalog = DraftTemplateCatalog()
    template = catalog.get_template(DraftType.GOVERNOR_DECREE)
    return DraftDocument.model_validate(template)


def test_validator_forces_draft_metadata_and_collects_questions() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNOR_DECREE)
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNOR_DECREE,
        prompt="Подготовь указ о мерах поддержки семей.",
        draft_year=2027,
    )

    result = DraftValidator().apply(
        _template_document(),
        profile=profile,
        request=request,
    )

    assert result.stage == "draft"
    assert result.place == "Калининград"
    assert result.issuer == "Губернатор Калининградской области"
    assert result.draft_year == 2027
    assert result.document_date is None
    assert result.registration_number is None
    assert {item.path for item in result.missing_fields} >= {
        "/title",
        "/legal_bases",
        "/signature_block",
        "/executor",
    }


def test_validator_drops_empty_clauses_and_renumbers() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_ORDER)
    document = _template_document()
    data = document.model_dump(mode="json")
    data.update(
        {
            "document_type": DraftType.GOVERNMENT_ORDER.value,
            "clauses": [
                {"id": "c1", "number": 1, "text": None},
                {"id": "c2", "number": 2, "text": "Утвердить план мероприятий."},
                {"id": "c3", "number": 3, "text": ""},
                {"id": "c4", "number": 4, "text": "Контроль возложить на министерство."},
            ],
        }
    )
    document = DraftDocument.model_validate(data)
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_ORDER,
        prompt="Подготовь распоряжение о плане мероприятий.",
    )

    result = DraftValidator().apply(document, profile=profile, request=request)

    assert [clause.number for clause in result.clauses] == [1, 2]
    assert result.clauses[0].text == "Утвердить план мероприятий."


def test_validator_removes_questions_when_fields_are_filled() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    document = _template_document()
    data = document.model_dump(mode="json")
    data.update(
        {
            "document_type": DraftType.GOVERNMENT_RESOLUTION.value,
            "title": "О порядке предоставления субсидий.",
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "kind": "other",
                    "text": "Утвердить порядок предоставления субсидий.",
                }
            ],
            "legal_bases": [{"title": "Бюджетный кодекс Российской Федерации"}],
            "signature_block": {
                "position": "Губернатор Калининградской области",
                "name": "И.И. Иванов",
            },
            "executor": {"full_name": "Петров Пётр Петрович", "phone": "+7 4012"},
            "explanatory_note": {"title": "Пояснительная записка"},
        }
    )
    document = DraftDocument.model_validate(data)
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        prompt="Подготовь постановление о субсидиях.",
    )

    result = DraftValidator().apply(document, profile=profile, request=request)

    assert result.title == "О порядке предоставления субсидий"
    assert result.clauses[0].number == 1
    assert result.missing_fields == []
