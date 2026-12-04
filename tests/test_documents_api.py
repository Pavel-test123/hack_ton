from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from docflow_agent.api.depends import get_current_user, get_repository
from docflow_agent.api.documents import router as documents_router
from docflow_agent.api.errors import register_exception_handlers
from docflow_agent.infrastructure.postgres.models.document import Document


class FakeRepository:
    def __init__(self) -> None:
        self.last_list: dict[str, Any] = {}
        self.updated_text: str | None = None

    async def list(self, **kwargs: Any) -> tuple[list[Document], int]:
        self.last_list = kwargs
        return [], 0

    async def statistics(self) -> dict[str, int]:
        return {"total": 23, "important": 11}

    async def update_text(self, document_id: Any, text: str) -> Document | None:
        self.updated_text = text
        now = datetime.now(UTC)
        return Document(
            id=document_id,
            source="pravo.gov.ru",
            external_id="test-1",
            title="Тестовый документ",
            text=text,
            needs_ocr=False,
            status="parsed",
            analysis_status="pending",
            raw_meta={},
            created_at=now,
            updated_at=now,
        )


def make_client(repository: FakeRepository) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(documents_router)
    app.dependency_overrides[get_repository] = lambda: repository
    app.dependency_overrides[get_current_user] = lambda: "test-user"
    return TestClient(app)


def test_document_filters_are_passed_to_repository() -> None:
    repository = FakeRepository()
    client = make_client(repository)

    response = client.get(
        "/api/v1/documents"
        "?q=бюджет&importance=important&source=pravo.gov.ru"
        "&analysis_status=done&date_from=2026-01-01&date_to=2026-12-31"
        "&limit=10&offset=20"
    )

    assert response.status_code == 200
    assert repository.last_list["query"] == "бюджет"
    assert repository.last_list["importance"] == "important"
    assert repository.last_list["source"] == "pravo.gov.ru"
    assert repository.last_list["analysis_status"] == "done"
    assert repository.last_list["limit"] == 10
    assert repository.last_list["offset"] == 20


def test_document_text_update_resets_pending_status() -> None:
    repository = FakeRepository()
    client = make_client(repository)
    document_id = uuid4()

    response = client.patch(
        f"/api/v1/documents/{document_id}/text",
        json={"text": "Исправленный текст документа"},
    )

    assert response.status_code == 200
    assert response.json()["text"] == "Исправленный текст документа"
    assert repository.updated_text == "Исправленный текст документа"


def test_document_stats_endpoint() -> None:
    client = make_client(FakeRepository())

    response = client.get("/api/v1/documents/stats")

    assert response.status_code == 200
    assert response.json()["total"] == 23
