from datetime import date
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from docflow_agent.domain.use_cases import review_local_documents as local_module
from docflow_agent.domain.use_cases.review_local_documents import (
    ReviewLocalDocumentsUseCase,
)
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.finding_severity import FindingSeverity
from docflow_agent.schemas.review.reference_info import ReferenceInfo

_ACT_ID = uuid4()


def _local_document(**overrides: Any) -> SimpleNamespace:
    values = {
        "id": _ACT_ID,
        "external_id": "3900202406280006",
        "source": "pravo.gov.ru",
        "doc_type": "Указ",
        "title": "Об утверждении инструкции по делопроизводству",
        "number": "58-у",
        "document_date": date(2024, 6, 28),
        "publish_date": date(2024, 6, 28),
        "authority": "Губернатор Калининградской области",
        "region": "Калининградская область",
        "url": "https://publication.pravo.gov.ru/document/3900202406280006",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _reference(**overrides: Any) -> ReferenceInfo:
    values = {
        "id": "REF-001",
        "act_type": "Указ",
        "number": "58-у",
        "date": date(2024, 6, 28),
        "date_text": "28 июня 2024 года",
        "title": "Об утверждении инструкции по делопроизводству",
        "found_in_registry": False,
        "official_url": "https://publication.pravo.gov.ru/search?q=58-y",
        "quote": "Указ Губернатора от 28 июня 2024 года № 58-у",
    }
    values.update(overrides)
    return ReferenceInfo(**values)


class FakeRepo:
    documents: list[SimpleNamespace] = []
    search_results: list[SimpleNamespace] = []

    def __init__(self, session: Any) -> None:
        self._session = session

    async def find_by_number(self, number, *, document_date=None):
        return self.documents

    async def search(self, query, *, limit):
        return self.search_results[:limit]


class FakeSession:
    async def __aenter__(self) -> object:
        return object()

    async def __aexit__(self, *args: Any) -> bool:
        return False


class FakeDatabase:
    def session(self) -> FakeSession:
        return FakeSession()


class FailingDatabase:
    def session(self):
        raise RuntimeError("database unavailable")


def _use_case(monkeypatch: Any) -> ReviewLocalDocumentsUseCase:
    monkeypatch.setattr(local_module, "DocumentRepository", FakeRepo)
    return ReviewLocalDocumentsUseCase(FakeDatabase())  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_reference_is_enriched_from_local_base(monkeypatch: Any) -> None:
    FakeRepo.documents = [_local_document()]
    FakeRepo.search_results = []

    references, related, findings = await _use_case(monkeypatch).execute(
        ActDocument(),
        [_reference()],
    )

    assert related == []
    assert len(references[0].local_matches) == 1
    assert references[0].local_matches[0].number == "58-у"
    assert any(
        finding.type == "REFERENCE_LOCAL_ONLY"
        and finding.severity is FindingSeverity.INFO
        for finding in findings
    )


@pytest.mark.asyncio
async def test_local_title_mismatch_is_minor(monkeypatch: Any) -> None:
    FakeRepo.documents = [
        _local_document(title="Об утверждении регламента делопроизводства")
    ]
    FakeRepo.search_results = []

    _, _, findings = await _use_case(monkeypatch).execute(
        ActDocument(),
        [_reference(title="Об утверждении инструкции по делопроизводству")],
    )

    finding = next(
        item for item in findings if item.type == "REFERENCE_LOCAL_TITLE_MISMATCH"
    )
    assert finding.severity is FindingSeverity.MINOR


@pytest.mark.asyncio
async def test_wrong_number_is_not_a_local_match(monkeypatch: Any) -> None:
    FakeRepo.documents = [_local_document(number="161")]
    FakeRepo.search_results = []

    references, _, findings = await _use_case(monkeypatch).execute(
        ActDocument(),
        [_reference(number="61", title=None)],
    )

    assert references[0].local_matches == []
    assert findings == []


@pytest.mark.asyncio
async def test_related_local_documents_are_returned(monkeypatch: Any) -> None:
    FakeRepo.documents = []
    FakeRepo.search_results = [_local_document()]

    document = ActDocument(metadata={"title": "О порядке предоставления субсидий"})
    references, related, _ = await _use_case(monkeypatch).execute(document, [])

    assert references == []
    assert len(related) == 1
    assert related[0].match_kind == "related"


@pytest.mark.asyncio
async def test_local_search_failure_does_not_break_review(monkeypatch: Any) -> None:
    monkeypatch.setattr(local_module, "DocumentRepository", FakeRepo)
    reference = _reference()

    references, related, findings = await ReviewLocalDocumentsUseCase(
        FailingDatabase()  # type: ignore[arg-type]
    ).execute(ActDocument(), [reference])

    assert references == [reference]
    assert related == []
    assert findings == []
