from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from docflow_agent.api.depends import (
    get_current_user,
    get_document_note_repository,
    get_repository,
)
from docflow_agent.api.documents import router as documents_router
from docflow_agent.api.errors import register_exception_handlers

DOCUMENT_ID = uuid4()
TEXT = "Отчёт предоставляется ежеквартально. Срок — до 10 числа."


class _FakeDocumentRepository:
    def __init__(self, text: str | None = TEXT) -> None:
        self._document = SimpleNamespace(id=DOCUMENT_ID, text=text)

    async def get(self, document_id: UUID):
        if document_id != DOCUMENT_ID:
            return None
        return self._document


class _FakeNoteRepository:
    def __init__(self) -> None:
        self.notes: dict[UUID, SimpleNamespace] = {}

    async def list(self, document_id, *, status=None, limit=200, offset=0):
        items = [
            note
            for note in self.notes.values()
            if note.document_id == document_id
            and (status is None or note.status == status)
        ]
        items.sort(key=lambda note: (note.created_at, note.id))
        return items[offset : offset + limit], len(items)

    async def create(
        self,
        *,
        document_id,
        author,
        text,
        quote,
        start_offset,
        end_offset,
        page,
    ):
        now = datetime.now(UTC)
        note = SimpleNamespace(
            id=uuid4(),
            document_id=document_id,
            author=author,
            text=text,
            quote=quote,
            start_offset=start_offset,
            end_offset=end_offset,
            page=page,
            status="open",
            created_at=now,
            updated_at=now,
        )
        self.notes[note.id] = note
        return note

    async def update(self, document_id, note_id, *, text=None, status=None):
        note = self.notes.get(note_id)
        if note is None or note.document_id != document_id:
            return None
        if text is not None:
            note.text = text
        if status is not None:
            note.status = status
        note.updated_at = datetime.now(UTC)
        return note

    async def delete(self, document_id, note_id) -> bool:
        note = self.notes.get(note_id)
        if note is None or note.document_id != document_id:
            return False
        del self.notes[note_id]
        return True


def _client(
    *,
    document_text: str | None = TEXT,
) -> tuple[TestClient, _FakeNoteRepository]:
    notes = _FakeNoteRepository()
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(documents_router)
    app.dependency_overrides[get_repository] = lambda: _FakeDocumentRepository(
        document_text
    )
    app.dependency_overrides[get_document_note_repository] = lambda: notes
    app.dependency_overrides[get_current_user] = lambda: "test-user"
    return TestClient(app), notes


def test_create_document_level_note() -> None:
    client, _notes = _client()

    response = client.post(
        f"/api/v1/documents/{DOCUMENT_ID}/notes",
        json={"text": "Проверить сроки"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["text"] == "Проверить сроки"
    assert payload["quote"] is None
    assert payload["author"] == "test-user"
    assert payload["status"] == "open"


def test_create_fragment_note_resolves_offsets_from_quote() -> None:
    client, _notes = _client()
    quote = "ежеквартально"

    response = client.post(
        f"/api/v1/documents/{DOCUMENT_ID}/notes",
        json={"text": "Уточнить периодичность", "quote": quote},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["quote"] == quote
    start = TEXT.index(quote)
    assert payload["start_offset"] == start
    assert payload["end_offset"] == start + len(quote)


def test_create_fragment_note_rejects_mismatched_offsets() -> None:
    client, _notes = _client()

    response = client.post(
        f"/api/v1/documents/{DOCUMENT_ID}/notes",
        json={
            "text": "Уточнить",
            "quote": "ежеквартально",
            "start_offset": 0,
            "end_offset": 5,
        },
    )

    assert response.status_code == 422
    assert "не совпадает" in response.json()["detail"]


def test_create_fragment_note_rejects_missing_quote() -> None:
    client, _notes = _client()

    response = client.post(
        f"/api/v1/documents/{DOCUMENT_ID}/notes",
        json={"text": "Уточнить", "quote": "нет такой цитаты"},
    )

    assert response.status_code == 422
    assert "не найдена" in response.json()["detail"]


def test_note_text_cannot_be_blank() -> None:
    client, _notes = _client()

    response = client.post(
        f"/api/v1/documents/{DOCUMENT_ID}/notes",
        json={"text": "   "},
    )

    assert response.status_code == 422


def test_list_update_resolve_and_delete_note() -> None:
    client, _notes = _client()
    created = client.post(
        f"/api/v1/documents/{DOCUMENT_ID}/notes",
        json={"text": "Проверить сроки"},
    ).json()

    listed = client.get(f"/api/v1/documents/{DOCUMENT_ID}/notes")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == created["id"]

    updated = client.patch(
        f"/api/v1/documents/{DOCUMENT_ID}/notes/{created['id']}",
        json={"text": "Проверить сроки и адресата", "status": "resolved"},
    )
    assert updated.status_code == 200
    assert updated.json()["text"] == "Проверить сроки и адресата"
    assert updated.json()["status"] == "resolved"

    filtered = client.get(
        f"/api/v1/documents/{DOCUMENT_ID}/notes?status=resolved"
    )
    assert filtered.json()["total"] == 1

    deleted = client.delete(
        f"/api/v1/documents/{DOCUMENT_ID}/notes/{created['id']}"
    )
    assert deleted.status_code == 204
    assert (
        client.get(f"/api/v1/documents/{DOCUMENT_ID}/notes")
        .json()["total"]
        == 0
    )


def test_notes_for_unknown_document_return_404() -> None:
    client, _notes = _client()

    response = client.get(f"/api/v1/documents/{uuid4()}/notes")

    assert response.status_code == 404


def test_missing_note_returns_404() -> None:
    client, _notes = _client()

    response = client.delete(
        f"/api/v1/documents/{DOCUMENT_ID}/notes/{uuid4()}"
    )

    assert response.status_code == 404
