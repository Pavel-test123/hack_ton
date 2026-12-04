from datetime import date
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from docflow_agent.core.config import Settings
from docflow_agent.core.exceptions.llm_error import LLMError
from docflow_agent.domain.analysis.document_answer_draft import DocumentAnswerDraft
from docflow_agent.domain.analysis.extractive_document_answerer import (
    ExtractiveDocumentAnswerer,
)
from docflow_agent.domain.use_cases import ask_documents as ask_module
from docflow_agent.domain.use_cases.ask_documents import AskDocumentUseCase
from docflow_agent.schemas.document_chat_message import DocumentChatMessage

DOCUMENT = SimpleNamespace(
    id=uuid4(),
    external_id="doc-1",
    title="Постановление о субсидиях",
    text=(
        "Постановление вступает в силу с 1 января 2027 года. "
        "Субсидии предоставляются юридическим лицам."
    ),
    doc_type="Постановление",
    number="12",
    document_date=date(2026, 12, 1),
    publish_date=date(2026, 12, 2),
    authority="Правительство Калининградской области",
    region="Калининградская область",
    url="https://example.org/doc",
)


class FakeRepo:
    document: Any = DOCUMENT

    def __init__(self, session: Any) -> None:
        self._session = session

    async def get(self, document_id: Any) -> Any:
        return self.document


class FakeSession:
    async def __aenter__(self) -> object:
        return object()

    async def __aexit__(self, *args: Any) -> bool:
        return False


class FakeDatabase:
    def session(self) -> FakeSession:
        return FakeSession()


class FakeAnswerer:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[dict[str, Any]] = []

    async def answer(self, **kwargs: Any) -> DocumentAnswerDraft:
        self.calls.append(kwargs)
        if self.fail:
            raise LLMError("LLM недоступна")
        return DocumentAnswerDraft(
            answer="Срок — 1 января 2027 года.",
            method="llm",
            quotes=["Постановление вступает в силу с 1 января 2027 года."],
            suggested_questions=["Кого касаются субсидии?"],
        )


def make_use_case(
    monkeypatch: Any,
    *,
    llm: FakeAnswerer | None,
    llm_enabled: bool = False,
) -> AskDocumentUseCase:
    monkeypatch.setattr(ask_module, "DocumentRepository", FakeRepo)
    return AskDocumentUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        Settings(
            llm_enabled=llm_enabled,
            llm_api_key="test" if llm_enabled else None,
            qa_max_text_chars=1000,
        ),
        llm,  # type: ignore[arg-type]
        ExtractiveDocumentAnswerer(),
    )


async def test_ask_falls_back_to_text_when_llm_disabled(monkeypatch: Any) -> None:
    use_case = make_use_case(monkeypatch, llm=None)

    result = await use_case.ask(
        document_id=DOCUMENT.id,
        question="Когда вступает в силу?",
        history=[],
    )

    assert result is not None
    assert result.method == "extractive"
    assert result.document_id == DOCUMENT.id
    assert result.document_title == DOCUMENT.title
    assert result.quotes


async def test_ask_uses_llm_and_passes_history(monkeypatch: Any) -> None:
    answerer = FakeAnswerer()
    use_case = make_use_case(monkeypatch, llm=answerer, llm_enabled=True)
    history = [DocumentChatMessage(role="user", content="О чём документ?")]

    result = await use_case.ask(
        document_id=DOCUMENT.id,
        question="Когда вступает в силу?",
        history=history,
    )

    assert result is not None
    assert result.method == "llm"
    assert result.answer == "Срок — 1 января 2027 года."
    assert answerer.calls[0]["question"] == "Когда вступает в силу?"
    assert answerer.calls[0]["history"] == [("user", "О чём документ?")]
    assert "Постановление" in answerer.calls[0]["metadata"]


async def test_ask_falls_back_when_llm_fails(monkeypatch: Any) -> None:
    use_case = make_use_case(
        monkeypatch,
        llm=FakeAnswerer(fail=True),
        llm_enabled=True,
    )

    result = await use_case.ask(
        document_id=DOCUMENT.id,
        question="Когда вступает в силу?",
        history=[],
    )

    assert result is not None
    assert result.method == "extractive"


async def test_ask_returns_none_for_missing_document(monkeypatch: Any) -> None:
    monkeypatch.setattr(ask_module, "DocumentRepository", FakeRepo)
    monkeypatch.setattr(FakeRepo, "document", None)
    use_case = AskDocumentUseCase(
        FakeDatabase(),  # type: ignore[arg-type]
        Settings(llm_enabled=False),
        None,  # type: ignore[arg-type]
        ExtractiveDocumentAnswerer(),
    )
    try:
        result = await use_case.ask(
            document_id=uuid4(),
            question="О чём документ?",
            history=[],
        )
    finally:
        monkeypatch.setattr(FakeRepo, "document", DOCUMENT)

    assert result is None
