"""Сценарий ответов ИИ-агента на вопросы о документе."""

from datetime import date
from uuid import UUID

from pydantic import ValidationError

from ...core.config import Settings
from ...core.exceptions.llm_error import LLMError
from ...core.logger import get_logger
from ...infrastructure.llm.document_answerer import DocumentAnswerer
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.models.document import Document
from ...infrastructure.postgres.repositories.document_repository import DocumentRepository
from ...schemas.document_answer import DocumentAnswer
from ...schemas.document_chat_message import DocumentChatMessage
from ..analysis.document_answer_draft import DocumentAnswerDraft
from ..analysis.extractive_document_answerer import ExtractiveDocumentAnswerer

logger = get_logger(__name__)


class AskDocumentUseCase:
    """Отвечает на вопрос по одному документу с LLM и текстовым фолбэком."""

    def __init__(
        self,
        database: Database,
        settings: Settings,
        llm: DocumentAnswerer,
        fallback: ExtractiveDocumentAnswerer,
    ) -> None:
        self._database = database
        self._settings = settings
        self._llm = llm
        self._fallback = fallback

    async def ask(
        self,
        *,
        document_id: UUID,
        question: str,
        history: list[DocumentChatMessage],
    ) -> DocumentAnswer | None:
        """Возвращает ответ или None, если документа нет."""
        async with self._database.session() as session:
            document = await DocumentRepository(session).get(document_id)
        if document is None:
            return None

        draft = await self._build_answer(document, question, history)
        return DocumentAnswer(
            document_id=document.id,
            document_title=document.title,
            question=question,
            answer=draft.answer,
            method=draft.method,
            quotes=draft.quotes,
            suggested_questions=draft.suggested_questions,
        )

    async def _build_answer(
        self,
        document: Document,
        question: str,
        history: list[DocumentChatMessage],
    ) -> DocumentAnswerDraft:
        metadata = self._metadata(document)
        text = (document.text or "")[: self._settings.qa_max_text_chars]

        if (
            self._settings.llm_enabled
            and self._settings.llm_api_key
            and (text.strip() or document.title.strip())
        ):
            try:
                return await self._llm.answer(
                    title=document.title,
                    metadata=metadata,
                    text=text,
                    question=question,
                    history=[(item.role, item.content) for item in history],
                )
            except (LLMError, ValidationError) as exc:
                logger.warning(
                    "LLM не ответила на вопрос по документу %s: %s",
                    document.external_id,
                    exc,
                )

        return self._fallback.answer(
            title=document.title,
            metadata=metadata,
            text=text,
            question=question,
            history=[(item.role, item.content) for item in history],
        )

    @staticmethod
    def _metadata(document: Document) -> str:
        parts = [
            document.doc_type,
            f"№ {document.number}" if document.number else None,
            f"дата документа: {_format_date(document.document_date)}"
            if document.document_date
            else None,
            f"дата публикации: {_format_date(document.publish_date)}"
            if document.publish_date
            else None,
            document.authority,
            document.region,
            document.url,
        ]
        return " · ".join(part for part in parts if part)


def _format_date(value: date) -> str:
    return value.strftime("%d.%m.%Y")
