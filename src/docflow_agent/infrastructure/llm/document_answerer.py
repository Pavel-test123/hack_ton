"""Ответы на вопросы о документе через LLM."""

import re

from ...core.config import Settings
from ...core.exceptions.llm_error import LLMError
from ...domain.analysis.document_answer_draft import DocumentAnswerDraft
from .client import LLMClient
from .document_answer_payload import LLMDocumentAnswerPayload
from .prompts.document_question import (
    DOCUMENT_QUESTION_SYSTEM_PROMPT,
    build_document_question_prompt,
)

_WHITESPACE_RE = re.compile(r"\s+")


class DocumentAnswerer:
    """Отвечает на вопросы только по переданному тексту документа."""

    def __init__(self, client: LLMClient, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def answer(
        self,
        *,
        title: str,
        metadata: str,
        text: str,
        question: str,
        history: list[tuple[str, str]],
    ) -> DocumentAnswerDraft:
        truncated = text[: self._settings.qa_max_text_chars]
        raw = await self._client.complete_json(
            system_prompt=DOCUMENT_QUESTION_SYSTEM_PROMPT,
            user_prompt=build_document_question_prompt(
                title=title,
                metadata=metadata,
                text=truncated,
                question=question,
                history=history,
            ),
        )
        payload = LLMDocumentAnswerPayload.model_validate(raw)
        answer = payload.answer.strip()
        if not answer:
            raise LLMError("LLM вернула пустой ответ на вопрос")

        return DocumentAnswerDraft(
            answer=answer,
            method="llm",
            quotes=self._valid_quotes(payload.quotes, truncated),
            suggested_questions=[
                item.strip()
                for item in payload.suggested_questions
                if item.strip()
            ][:4],
        )

    @staticmethod
    def _valid_quotes(quotes: list[str], text: str) -> list[str]:
        """Оставляет только цитаты, которые действительно есть в тексте."""
        normalized_text = _WHITESPACE_RE.sub(" ", text.casefold())
        valid: list[str] = []
        for quote in quotes:
            normalized = _WHITESPACE_RE.sub(" ", quote.casefold()).strip()
            if len(normalized) < 12 or normalized in valid:
                continue
            if normalized in normalized_text:
                valid.append(quote.strip())
        return valid[:5]
