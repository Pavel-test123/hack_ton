from datetime import date
from types import SimpleNamespace

import pytest

from docflow_agent.core.config import Settings
from docflow_agent.domain.use_cases import ingest_document as ingest_module
from docflow_agent.domain.use_cases.ingest_document import IngestDocumentUseCase
from docflow_agent.infrastructure.parsing.models import ParsedDocument
from docflow_agent.infrastructure.parsing.pravo_item import PravoListItem
from docflow_agent.infrastructure.storage.stored_file import StoredFile


class FakeRepo:
    known: set[str] = set()

    def __init__(self, session) -> None:
        self._session = session

    async def exists(self, external_id: str) -> bool:
        return external_id in self.known

    async def upsert(self, parsed: ParsedDocument, stored=None):
        created = parsed.external_id not in self.known
        self.known.add(parsed.external_id)
        return SimpleNamespace(external_id=parsed.external_id, title=parsed.title), created


class FakeSession:
    async def __aenter__(self):
        return object()

    async def __aexit__(self, *args):
        return False


class FakeDatabase:
    def session(self):
        return FakeSession()


class FakeStorage:
    async def save(self, external_id, data, *, published=None, suffix=".pdf"):
        return StoredFile(path=f"data/{external_id}.pdf", sha256="hash", size=len(data))


class FakePravo:
    async def list_new(self, lookback_days=None):
        return [
            PravoListItem(eo_number="one", block="region39", raw={}),
            PravoListItem(eo_number="two", block="region39", raw={}),
        ]

    async def fetch_document(self, item):
        return (
            ParsedDocument(
                source="pravo.gov.ru",
                external_id=item.eo_number,
                title=f"Документ {item.eo_number}",
                region="Калининградская область",
                publish_date=date(2026, 12, 3),
                text="текст",
            ),
            b"%PDF-1.4",
        )


class FakeGovRu:
    async def list_rss(self):
        return []


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        govru_enabled=False,
    )


async def test_sync_creates_only_new_documents(monkeypatch, settings: Settings) -> None:
    FakeRepo.known = set()
    monkeypatch.setattr(ingest_module, "DocumentRepository", FakeRepo)

    use_case = IngestDocumentUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        FakeStorage(),  # type: ignore[arg-type]
        FakePravo(),  # type: ignore[arg-type]
        FakeGovRu(),  # type: ignore[arg-type]
        settings,
    )

    first = await use_case.sync()
    second = await use_case.sync()

    assert first.created == 2
    assert first.skipped == 0
    assert second.created == 0
    assert second.skipped == 2
