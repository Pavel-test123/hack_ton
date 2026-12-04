import pytest

from docflow_agent.infrastructure.drafts.subtype_catalog import DraftSubtypeCatalog
from docflow_agent.infrastructure.drafts.template_catalog import DraftTemplateCatalog
from docflow_agent.schemas.drafts.draft_type import DraftType


def test_catalog_lists_available_subtypes_for_document_type() -> None:
    catalog = DraftSubtypeCatalog()

    subtypes = catalog.list_for(DraftType.GOVERNMENT_ORDER)

    ids = {item.id for item in subtypes}
    assert "amendment" in ids
    assert "repeal" in ids
    assert "amendment" not in {item.label for item in subtypes}


def test_catalog_returns_all_26_subtypes() -> None:
    catalog = DraftSubtypeCatalog()

    assert len(catalog.list_all()) == 26


def test_catalog_resolves_subtype_and_merges_patch() -> None:
    catalog = DraftSubtypeCatalog()
    subtype = catalog.get(DraftType.GOVERNOR_ORDER, "amendment")
    base = DraftTemplateCatalog().get_template(DraftType.GOVERNOR_ORDER)

    merged = subtype.merge_into(base)

    assert subtype.id == "amendment"
    assert subtype.document_type is DraftType.GOVERNOR_ORDER
    assert subtype.generation_rules
    assert merged["clauses"][0]["kind"] == "amendment"
    assert merged["clauses"][0]["text"] is None
    assert base["clauses"][0]["kind"] == "other"


def test_catalog_rejects_subtype_for_wrong_document_type() -> None:
    catalog = DraftSubtypeCatalog()

    with pytest.raises(ValueError):
        catalog.get(DraftType.GOVERNMENT_RESOLUTION, "quarantine")


def test_catalog_rejects_unknown_subtype() -> None:
    catalog = DraftSubtypeCatalog()

    with pytest.raises(ValueError):
        catalog.get(DraftType.GOVERNMENT_ORDER, "unknown")
