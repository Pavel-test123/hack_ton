from typing import Any
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from docflow_agent.api.depends import get_ask_document_use_case, get_current_user
from docflow_agent.api.documents import router as documents_router
from docflow_agent.api.errors import register_exception_handlers
from docflow_agent.schemas.document_answer import DocumentAnswer


class FakeUseCase:
    def __init__(self, answer: DocumentAnswer | None) -> None:
        self._answer = answer
        self.last_call: dict[str, Any] = {}

    async def ask(self, **kwargs: Any) -> DocumentAnswer | None:
        self.last_call = kwargs
        return self._answer


def make_client(use_case: FakeUseCase) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(documents_router)
    app.dependency_overrides[get_ask_document_use_case] = lambda: use_case
    app.dependency_overrides[get_current_user] = lambda: "test-user"
    return TestClient(app)


def test_ask_document_endpoint_returns_answer() -> None:
    document_id = uuid4()
    use_case = FakeUseCase(
        DocumentAnswer(
            document_id=document_id,
            document_title="Постановление о субсидиях",
            question="Когда вступает в силу?",
            answer="С 1 января 2027 года.",
            method="llm",
            quotes=["Постановление вступает в силу с 1 января 2027 года."],
            suggested_questions=["Кого касаются субсидии?"],
        )
    )
    client = make_client(use_case)

    response = client.post(
        f"/api/v1/documents/{document_id}/ask",
        json={
            "question": "Когда вступает в силу?",
            "history": [{"role": "user", "content": "О чём документ?"}],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "С 1 января 2027 года."
    assert payload["method"] == "llm"
    assert payload["quotes"]
    assert use_case.last_call["document_id"] == document_id
    assert use_case.last_call["question"] == "Когда вступает в силу?"
    assert use_case.last_call["history"][0].content == "О чём документ?"


def test_ask_document_endpoint_returns_404() -> None:
    client = make_client(FakeUseCase(None))

    response = client.post(
        f"/api/v1/documents/{uuid4()}/ask",
        json={"question": "О чём документ?", "history": []},
    )

    assert response.status_code == 404
    assert response.json()["code"] == "document_not_found"
