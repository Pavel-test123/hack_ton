from datetime import date
from types import SimpleNamespace
from uuid import uuid4

from docflow_agent.infrastructure.drafts import legal_registry as legal_registry_module
from docflow_agent.infrastructure.drafts.legal_registry import LegalRegistry
from docflow_agent.schemas.drafts.legal_reference import LegalReference
from docflow_agent.schemas.drafts.legal_reference_extraction import (
    LegalReferenceExtraction,
)
from docflow_agent.schemas.drafts.legal_reference_status import LegalReferenceStatus
from docflow_agent.schemas.drafts.registry_match_type import RegistryMatchType


class FakeRepo:
    documents: list[SimpleNamespace] = []
    search_results: list[SimpleNamespace] = []

    def __init__(self, session) -> None:
        self._session = session

    async def find_by_number(self, number, *, document_date=None):
        return self.documents

    async def search(self, query, *, limit):
        return self.search_results[:limit]

    async def get(self, document_id):
        return next(
            (item for item in self.documents if item.id == document_id),
            None,
        )


class FakeSession:
    async def __aenter__(self):
        return object()

    async def __aexit__(self, *args):
        return False


class FakeDatabase:
    def session(self):
        return FakeSession()


def _document() -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        title=(
            "Об утверждении инструкции по делопроизводству в исполнительных "
            "органах государственной власти Калининградской области"
        ),
        doc_type="Указ",
        number="58-у",
        document_date=date(2024, 6, 28),
        publish_date=date(2024, 6, 28),
        authority="Губернатор Калининградской области",
        region="Калининградская область",
        url="https://publication.pravo.gov.ru/document/3900202406280006",
        file_url=None,
        text="Текст акта.",
    )


async def test_registry_finds_exact_act_by_number(monkeypatch) -> None:
    FakeRepo.documents = [_document()]
    FakeRepo.search_results = []
    monkeypatch.setattr(
        legal_registry_module,
        "DocumentRepository",
        FakeRepo,
    )
    registry = LegalRegistry(FakeDatabase())  # type: ignore[arg-type]
    extraction = LegalReferenceExtraction(
        references=[
            LegalReference(
                act_type="Указ",
                number="58-у",
                date="2024-06-28",
            )
        ]
    )

    result = await registry.resolve(extraction)

    assert len(result.references) == 1
    check = result.references[0]
    assert check.status is LegalReferenceStatus.FOUND
    assert check.matched_act is not None
    assert check.matched_act.number == "58-у"
    assert check.matched_act.match_type is RegistryMatchType.NUMBER


async def test_registry_attaches_selected_uploaded_document(monkeypatch) -> None:
    document = _document()
    FakeRepo.documents = [document]
    FakeRepo.search_results = []
    monkeypatch.setattr(
        legal_registry_module,
        "DocumentRepository",
        FakeRepo,
    )
    registry = LegalRegistry(FakeDatabase())  # type: ignore[arg-type]
    context = await registry.resolve(LegalReferenceExtraction())

    result = await registry.attach_documents(context, [document.id])

    assert len(result.references) == 1
    check = result.references[0]
    assert check.status is LegalReferenceStatus.FOUND
    assert check.matched_act is not None
    assert check.matched_act.id == f"document:{document.id}"
    assert check.note == "Загруженный пользователем документ-основание."


async def test_registry_returns_similar_act_when_exact_missing(monkeypatch) -> None:
    FakeRepo.documents = []
    FakeRepo.search_results = [_document()]
    monkeypatch.setattr(
        legal_registry_module,
        "DocumentRepository",
        FakeRepo,
    )
    registry = LegalRegistry(FakeDatabase())  # type: ignore[arg-type]
    extraction = LegalReferenceExtraction(
        references=[
            LegalReference(
                act_type="Указ",
                title="Инструкция по делопроизводству",
            )
        ]
    )

    result = await registry.resolve(extraction)

    check = result.references[0]
    assert check.status is LegalReferenceStatus.SIMILAR
    assert check.matched_act is None
    assert len(check.similar_acts) == 1
    assert check.similar_acts[0].match_type is RegistryMatchType.SEMANTIC
