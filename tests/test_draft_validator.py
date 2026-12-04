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
        preamble="В целях поддержки семей с детьми.",
        body="1. Утвердить порядок предоставления мер поддержки семьям.",
        conclusion="Настоящий указ вступает в силу со дня опубликования.",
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
        preamble="В целях реализации плана мероприятий.",
        body="1. Утвердить план мероприятий по реализации проекта.",
        conclusion="Настоящее распоряжение вступает в силу со дня подписания.",
    )

    result = DraftValidator().apply(document, profile=profile, request=request)

    assert [clause.number for clause in result.clauses] == [1, 2, 3]
    assert result.clauses[0].text == "Утвердить план мероприятий."
    assert result.clauses[2].section == "conclusion"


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
        preamble="В целях поддержки получателей субсидий.",
        body="1. Утвердить порядок предоставления субсидий.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
    )

    result = DraftValidator().apply(document, profile=profile, request=request)

    assert result.title == "О порядке предоставления субсидий"
    assert result.clauses[0].number == 1
    assert result.missing_fields == []


def test_validator_drops_placeholder_content() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    document = _template_document()
    data = document.model_dump(mode="json")
    data.update(
        {
            "document_type": DraftType.GOVERNMENT_RESOLUTION.value,
            "title": "Придумай Сам",
            "preamble": "В соответствии с Придумай Сам.",
            "legal_bases": [{"title": "Придумай Сам"}],
            "clauses": [
                {
                    "id": "clause-1",
                    "number": 1,
                    "text": "придумай сам",
                }
            ],
        }
    )
    document = DraftDocument.model_validate(data)
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В целях поддержки граждан.",
        body="1. Утвердить порядок предоставления мер поддержки.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
    )

    result = DraftValidator().apply(document, profile=profile, request=request)

    assert result.title is None
    assert result.preamble == request.preamble
    assert result.input_preamble == request.preamble
    assert result.legal_bases == []
    assert all(
        "придумай сам" not in (clause.text or "").casefold()
        for clause in result.clauses
    )
    assert len(result.clauses) == 2
    assert {item.path for item in result.missing_fields} >= {
        "/title",
        "/legal_bases",
    }
    assert any(
        flag.code == "CONTENT_INSUFFICIENT" for flag in result.review_flags
    )


def test_validator_ignores_placeholder_request_fields() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    document = _template_document()
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В целях поддержки граждан.",
        body="1. Утвердить порядок предоставления мер поддержки.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
        title="1",
        executor_name="1",
        executor_phone="хз",
        signer_name="тест",
        signer_position="1",
    )

    result = DraftValidator().apply(document, profile=profile, request=request)

    assert result.title is None
    assert result.legal_bases == []
    assert result.executor.full_name is None
    assert result.executor.phone is None
    assert result.signature_block.name is None
    assert result.signature_block.position is None


def test_validator_applies_document_metadata_from_request() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    document = _template_document()
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble="В целях поддержки граждан.",
        body="1. Утвердить порядок предоставления мер поддержки.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
        document_date="2026-12-04",
        registration_number="123-п",
        place="Калининград",
    )

    result = DraftValidator().apply(document, profile=profile, request=request)

    assert result.document_date == "04.12.2026"
    assert result.registration_number == "123-п"
    assert result.place == "Калининград"


def test_validator_preserves_document_metadata_without_request() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    document = _template_document()
    data = document.model_dump(mode="json")
    data.update(
        {
            "document_date": "04.12.2026",
            "registration_number": "123-п",
            "place": "Калининград",
        }
    )
    document = DraftDocument.model_validate(data)

    result = DraftValidator().apply(document, profile=profile)

    assert result.document_date == "04.12.2026"
    assert result.registration_number == "123-п"
    assert result.place == "Калининград"


def test_validator_applies_structured_parts() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    document = _template_document()
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble=(
            "В целях обеспечения безопасности граждан и охраны "
            "общественного порядка"
        ),
        body=(
            "1. Установить требования к выгулу домашних собак "
            "на общественных территориях."
        ),
        conclusion=(
            "Контроль за исполнением возложить на заместителя "
            "Председателя Правительства Калининградской области."
        ),
    )

    result = DraftValidator().apply(document, profile=profile, request=request)

    assert result.preamble == request.preamble
    assert result.input_preamble == request.preamble
    assert result.input_body == request.body
    assert result.input_conclusion == request.conclusion
    assert any(clause.section == "body" for clause in result.clauses)
    assert any(clause.section == "conclusion" for clause in result.clauses)


def test_validator_removes_operative_formula_from_preamble() -> None:
    catalog = DraftTemplateCatalog()
    profile = catalog.get_profile(DraftType.GOVERNMENT_RESOLUTION)
    request = DraftCreateRequest(
        document_type=DraftType.GOVERNMENT_RESOLUTION,
        preamble=(
            "В соответствии с Бюджетным кодексом Российской Федерации "
            "Правительство Калининградской области устанавливает следующее."
        ),
        body="1. Утвердить порядок предоставления субсидий.",
        conclusion="Настоящее постановление вступает в силу со дня опубликования.",
    )

    result = DraftValidator().apply(
        _template_document(),
        profile=profile,
        request=request,
    )

    assert result.preamble == (
        "В соответствии с Бюджетным кодексом Российской Федерации."
    )
    assert "устанавливает следующее" not in (result.preamble or "").casefold()
    assert "постановляет" not in (result.preamble or "").casefold()

