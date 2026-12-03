from fastapi import FastAPI
from fastapi.testclient import TestClient

from docflow_agent.api.checks import router as checks_router
from docflow_agent.api.depends import (
    get_current_user,
    get_review_store,
    get_review_use_case,
    get_settings_dep,
)
from docflow_agent.api.errors import register_exception_handlers
from docflow_agent.core.config import Settings
from docflow_agent.infrastructure.review.review_store import ReviewStore
from docflow_agent.schemas.review.review_progress_event import ReviewProgressEvent
from docflow_agent.schemas.review.review_report import ReviewReport
from docflow_agent.schemas.review.review_status import ReviewStatus


class _FakeUseCase:
    async def execute(
        self,
        data: bytes,
        *,
        source_file: str | None = None,
        progress=None,
    ):
        if progress is not None:
            await progress(
                ReviewProgressEvent(
                    stage="parsed",
                    percent=50,
                    message="PDF распознан",
                )
            )
        return ReviewReport(
            status=ReviewStatus.READY_FOR_REVIEW,
            summary=f"Проверен {source_file}",
        )


def _client() -> tuple[TestClient, ReviewStore]:
    store = ReviewStore()
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(checks_router)
    app.dependency_overrides[get_review_use_case] = lambda: _FakeUseCase()
    app.dependency_overrides[get_review_store] = lambda: store
    app.dependency_overrides[get_current_user] = lambda: "test-user"
    app.dependency_overrides[get_settings_dep] = lambda: Settings(
        api_token=None,
        max_download_bytes=1024 * 1024,
    )
    return TestClient(app), store


def test_create_check_and_read_it_back() -> None:
    client, _store = _client()

    response = client.post(
        "/api/v1/checks",
        files={"file": ("act.pdf", b"%PDF-1.4 test", "application/pdf")},
        headers={"X-API-Token": "dev-token"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready_for_review"
    assert "act.pdf" in payload["summary"]

    review_id = payload["review_id"]
    second = client.get(f"/api/v1/checks/{review_id}")
    third = client.get(f"/api/v1/checks/{review_id}/json")

    assert second.status_code == 200
    assert second.json()["review_id"] == review_id
    assert third.status_code == 200
    assert f"review-{review_id}.json" in third.headers["content-disposition"]


def test_rejects_non_pdf_and_missing_check() -> None:
    client, _store = _client()

    response = client.post(
        "/api/v1/checks",
        files={"file": ("act.txt", b"plain text", "text/plain")},
    )
    missing = client.get("/api/v1/checks/11111111-1111-4111-8111-111111111111")

    assert response.status_code == 415
    assert missing.status_code == 404


def test_websocket_streams_progress_and_report() -> None:
    client, _store = _client()

    with client.websocket_connect(
        "/api/v1/checks/ws?token=dev-token&filename=act.pdf"
    ) as socket:
        socket.send_bytes(b"%PDF-1.4 test")
        progress = socket.receive_json()
        final = socket.receive_json()

    assert progress["stage"] == "parsed"
    assert progress["percent"] == 50
    assert final["stage"] == "done"
    assert final["percent"] == 100
    assert final["report"]["status"] == "ready_for_review"
