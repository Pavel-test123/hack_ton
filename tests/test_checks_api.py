from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient

from docflow_agent.api.checks import get_fix_planner
from docflow_agent.api.checks import router as checks_router
from docflow_agent.api.depends import (
    get_current_user,
    get_review_file_store,
    get_review_store,
    get_review_use_case,
    get_settings_dep,
)
from docflow_agent.api.errors import register_exception_handlers
from docflow_agent.core.config import Settings
from docflow_agent.domain.use_cases.review_document import ReviewDocumentUseCase
from docflow_agent.infrastructure.postgres.models.review import Review
from docflow_agent.infrastructure.review.review_file_store import ReviewFileStore
from docflow_agent.infrastructure.review.review_store import ReviewStore
from docflow_agent.schemas.review.fix_plan import FixPlan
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
            document={
                "metadata": {
                    "source_file": source_file,
                    "title": "Тестовый акт",
                }
            },
        )


class _FakeStore:
    def __init__(self) -> None:
        self.items: dict[UUID, Review] = {}

    async def save(
        self,
        report: ReviewReport,
        *,
        created_by: str | None = None,
    ) -> None:
        metadata = report.document.metadata
        self.items[report.review_id] = Review(
            id=report.review_id,
            created_at=report.created_at,
            status=report.status.value,
            score=report.scores.overall,
            counts=report.counts.model_dump(mode="json"),
            source_file=metadata.source_file,
            title=metadata.title,
            issuer=metadata.issuer,
            document_type=(
                report.document.document_type.value
                if report.document.document_type is not None
                else None
            ),
            approval_status="pending",
            created_by=created_by,
            payload=report.model_dump(mode="json"),
        )

    async def get(self, review_id: UUID) -> ReviewReport | None:
        review = self.items.get(review_id)
        if review is None:
            return None
        return ReviewReport.model_validate(review.payload)

    async def list(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        status: str | None = None,
        approval: str | None = None,
    ) -> tuple[list[Review], int]:
        items = sorted(
            self.items.values(),
            key=lambda item: (item.created_at, item.id),
            reverse=True,
        )
        if status:
            items = [item for item in items if item.status == status]
        if approval:
            items = [
                item for item in items if item.approval_status == approval
            ]
        return items[offset : offset + limit], len(items)

    async def set_approval(
        self,
        review_id: UUID,
        *,
        status: str,
        comment: str | None,
        actor: str,
    ) -> Review | None:
        review = self.items.get(review_id)
        if review is None:
            return None
        review.approval_status = status
        review.approval_comment = comment
        review.approved_by = actor
        return review


class _FakeFixPlanner:
    async def plan(self, report: ReviewReport, instruction: str | None = None):
        return FixPlan(
            review_id=report.review_id,
            summary=f"Правки для {report.review_id}",
            items=[],
        )


class _FakeContainer:
    def __init__(self, use_case, store: _FakeStore, settings: Settings) -> None:
        self._use_case = use_case
        self._store = store
        self._settings = settings

    async def get(self, type_):
        if type_ is ReviewDocumentUseCase:
            return self._use_case
        if type_ is ReviewStore:
            return self._store
        if type_ is Settings:
            return self._settings
        raise LookupError(type_)


def _client(tmp_path: Path) -> tuple[TestClient, _FakeStore]:
    store = _FakeStore()
    settings = Settings(
        api_token="dev-token",
        max_download_bytes=1024 * 1024,
        review_storage_dir=tmp_path,
    )
    app = FastAPI()
    app.state.container = _FakeContainer(_FakeUseCase(), store, settings)
    register_exception_handlers(app)
    app.include_router(checks_router)
    app.dependency_overrides[get_review_use_case] = lambda: _FakeUseCase()
    app.dependency_overrides[get_review_store] = lambda: store
    app.dependency_overrides[get_current_user] = lambda: "test-user"
    app.dependency_overrides[get_settings_dep] = lambda: settings
    app.dependency_overrides[get_fix_planner] = lambda: _FakeFixPlanner()
    app.dependency_overrides[get_review_file_store] = lambda: ReviewFileStore(
        tmp_path
    )
    return TestClient(app), store


def test_create_check_and_read_it_back(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)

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


def test_rejects_non_pdf_and_missing_check(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)

    response = client.post(
        "/api/v1/checks",
        files={"file": ("act.txt", b"plain text", "text/plain")},
    )
    missing = client.get("/api/v1/checks/11111111-1111-4111-8111-111111111111")

    assert response.status_code == 415
    assert missing.status_code == 404


def test_websocket_streams_progress_and_report(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)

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


def test_fix_endpoint_returns_plan(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)
    created = client.post(
        "/api/v1/checks",
        files={"file": ("act.pdf", b"%PDF-1.4 test", "application/pdf")},
        headers={"X-API-Token": "dev-token"},
    ).json()

    response = client.post(
        f"/api/v1/checks/{created['review_id']}/fix",
        json={"instruction": "Сделай формулировки короче"},
    )

    assert response.status_code == 200
    assert response.json()["review_id"] == created["review_id"]
    assert response.json()["summary"].startswith("Правки для")


def test_apply_fix_returns_docx(
    tmp_path: Path,
    monkeypatch,
) -> None:
    async def _fake_extract(_data: bytes, _settings: Settings) -> str:
        return "Отчёт предоставляется ежеквартально в срок до 10 числа."

    monkeypatch.setattr(
        "docflow_agent.api.checks.extract_source_text",
        _fake_extract,
    )
    client, _store = _client(tmp_path)
    created = client.post(
        "/api/v1/checks",
        files={"file": ("act.pdf", b"%PDF-1.4 test", "application/pdf")},
        headers={"X-API-Token": "dev-token"},
    ).json()

    response = client.post(
        f"/api/v1/checks/{created['review_id']}/fix/apply",
        json={
            "items": [
                {
                    "id": "FIX-001",
                    "title": "Единый срок отчётности",
                    "original": "ежеквартально",
                    "suggested": "ежемесячно",
                    "requires_legal_review": True,
                }
            ]
        },
    )

    assert response.status_code == 200
    assert "wordprocessingml" in response.headers["content-type"]
    assert "filename*=UTF-8''" in response.headers["content-disposition"]
    assert response.headers["x-applied-fixes"] == "1"
    assert response.content.startswith(b"PK")


def test_apply_fix_requires_saved_source(tmp_path: Path) -> None:
    client, store = _client(tmp_path)
    report = ReviewReport(
        created_at=datetime.now(UTC),
        status=ReviewStatus.READY_FOR_REVIEW,
        document={"metadata": {"source_file": "old.pdf"}},
    )
    import asyncio

    asyncio.run(store.save(report))

    response = client.post(
        f"/api/v1/checks/{report.review_id}/fix/apply",
        json={
            "items": [
                {
                    "id": "FIX-001",
                    "title": "Правка",
                    "original": "старое",
                    "suggested": "новое",
                }
            ]
        },
    )

    assert response.status_code == 409
    assert "Загрузите PDF повторно" in response.json()["detail"]


def test_lists_saved_checks_and_filters_by_status(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)
    for name in ("first.pdf", "second.pdf"):
        response = client.post(
            "/api/v1/checks",
            files={"file": (name, b"%PDF-1.4 test", "application/pdf")},
        )
        assert response.status_code == 200

    history = client.get("/api/v1/checks?limit=10&offset=0")
    filtered = client.get("/api/v1/checks?status=ready_for_review")
    empty = client.get("/api/v1/checks?status=blocked")

    assert history.status_code == 200
    payload = history.json()
    assert payload["total"] == 2
    assert payload["limit"] == 10
    assert payload["offset"] == 0
    assert {item["source_file"] for item in payload["items"]} == {
        "first.pdf",
        "second.pdf",
    }

    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2
    assert empty.status_code == 200
    assert empty.json()["total"] == 0


def test_approval_updates_history_and_filter(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)
    created = client.post(
        "/api/v1/checks",
        files={"file": ("approve.pdf", b"%PDF-1.4 test", "application/pdf")},
    ).json()

    response = client.patch(
        f"/api/v1/checks/{created['review_id']}/approval",
        json={"status": "approved", "comment": "Согласовано"},
    )
    approved = client.get("/api/v1/checks?approval=approved")
    rejected = client.get("/api/v1/checks?approval=rejected")

    assert response.status_code == 200
    assert response.json()["approval_status"] == "approved"
    assert response.json()["approval_comment"] == "Согласовано"
    assert response.json()["approved_by"] == "test-user"
    assert approved.json()["total"] == 1
    assert rejected.json()["total"] == 0


def test_review_list_item_contains_score_and_counts(tmp_path: Path) -> None:
    client, _store = _client(tmp_path)
    report = ReviewReport(
        created_at=datetime.now(UTC),
        status=ReviewStatus.BLOCKED,
        scores={"overall": 42},
        counts={"critical": 2, "major": 1, "total": 3},
        document={
            "document_type": "government_order",
            "metadata": {
                "source_file": "blocked.pdf",
                "title": "Блокирующий акт",
                "issuer": "Губернатор",
            },
        },
    )
    import asyncio

    asyncio.run(_store.save(report))

    response = client.get("/api/v1/checks?status=blocked")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["review_id"] == str(report.review_id)
    assert item["status"] == "blocked"
    assert item["score"] == 42
    assert item["counts"]["critical"] == 2
    assert item["source_file"] == "blocked.pdf"
    assert item["document_type"] == "government_order"
