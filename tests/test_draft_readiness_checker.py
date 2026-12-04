from docflow_agent.domain.drafts.draft_readiness_checker import DraftReadinessChecker
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_document import DraftDocument
from docflow_agent.schemas.drafts.draft_type import DraftType
from docflow_agent.schemas.drafts.missing_field import MissingField


def _document(*, missing: list[MissingField]) -> DraftDocument:
    template = DraftTemplateCatalog().get_template(DraftType.GOVERNMENT_RESOLUTION)
    template["missing_fields"] = [
        field.model_dump(mode="json") for field in missing
    ]
    return DraftDocument.model_validate(template)


def test_document_with_blocking_fields_is_not_renderable() -> None:
    document = _document(
        missing=[
            MissingField(path="/title", question="Предмет?"),
            MissingField(path="/clauses", question="Решение?"),
        ]
    )

    checker = DraftReadinessChecker()
    annotated, renderable = checker.apply(document)

    assert renderable is False
    assert checker.is_renderable(document) is False
    assert any(
        flag.code == "DRAFT_REQUIRES_REVISION" for flag in annotated.review_flags
    )


def test_document_with_only_non_blocking_fields_is_renderable() -> None:
    document = _document(
        missing=[
            MissingField(path="/explanatory_note", question="Записка?"),
            MissingField(path="/legal_bases", question="Основание?"),
        ]
    )

    checker = DraftReadinessChecker()
    annotated, renderable = checker.apply(document)

    assert renderable is True
    assert checker.blocking_fields(document) == []
    assert all(
        flag.code != "DRAFT_REQUIRES_REVISION" for flag in annotated.review_flags
    )
