"""Извлечение правовых ссылок и поисковых запросов из запроса."""

from pydantic import ValidationError

from ...core.config import Settings
from ...core.exceptions.llm_error import LLMError
from ...core.logger import get_logger
from ...schemas.drafts.draft_create_request import DraftCreateRequest
from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.legal_reference import LegalReference
from ...schemas.drafts.legal_reference_extraction import LegalReferenceExtraction
from ..llm.client import LLMClient
from ..llm.prompts.legal_reference_extraction import (
    LEGAL_REFERENCE_SYSTEM_PROMPT,
    build_legal_reference_prompt,
)

logger = get_logger(__name__)


class LegalReferenceExtractor:
    """Просит LLM разобрать ссылки и подготовить запросы к реестру."""

    def __init__(self, client: LLMClient, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def extract(
        self,
        request: DraftCreateRequest,
        *,
        answers: dict[str, str] | None = None,
    ) -> LegalReferenceExtraction:
        prompt = "\n".join(
            part
            for part in (
                request.prompt,
                request.preamble,
                request.body,
                request.conclusion,
                request.validity_term,
            )
            if part
        )
        return await self._extract(
            prompt=prompt,
            title=request.title,
            legal_bases=request.legal_bases,
            answers=answers,
        )

    async def extract_for_revision(
        self,
        document: DraftDocument,
        instruction: str,
        *,
        answers: dict[str, str] | None = None,
    ) -> LegalReferenceExtraction:
        legal_bases = "; ".join(
            base.title or base.number or ""
            for base in document.legal_bases
            if base.title or base.number
        )
        return await self._extract(
            prompt=instruction,
            title=document.title,
            legal_bases=legal_bases or None,
            answers=answers,
        )

    async def _extract(
        self,
        *,
        prompt: str,
        title: str | None,
        legal_bases: str | None,
        answers: dict[str, str] | None,
    ) -> LegalReferenceExtraction:
        if not self._settings.llm_enabled or not self._settings.llm_api_key:
            return self._fallback(
                prompt=prompt,
                title=title,
                legal_bases=legal_bases,
            )

        try:
            raw = await self._client.complete_json(
                system_prompt=LEGAL_REFERENCE_SYSTEM_PROMPT,
                user_prompt=build_legal_reference_prompt(
                    prompt=prompt,
                    title=title,
                    legal_bases=legal_bases,
                    answers=answers,
                ),
            )
            extraction = LegalReferenceExtraction.model_validate(raw)
            return self._normalize(extraction, prompt=prompt, title=title)
        except (LLMError, ValidationError) as exc:
            logger.warning(
                "Не удалось извлечь правовые ссылки через LLM, использую fallback: %s",
                exc,
            )
            return self._fallback(
                prompt=prompt,
                title=title,
                legal_bases=legal_bases,
            )

    def _fallback(
        self,
        *,
        prompt: str,
        title: str | None,
        legal_bases: str | None,
    ) -> LegalReferenceExtraction:
        references: list[LegalReference] = []
        for raw in self._split_bases(legal_bases):
            references.append(LegalReference(raw=raw, title=raw))
        return self._normalize(
            LegalReferenceExtraction(
                references=references,
                search_queries=[prompt, title or ""],
            ),
            prompt=prompt,
            title=title,
        )

    def _normalize(
        self,
        extraction: LegalReferenceExtraction,
        *,
        prompt: str,
        title: str | None,
    ) -> LegalReferenceExtraction:
        queries = [
            query.strip()
            for query in extraction.search_queries
            if query and query.strip()
        ]
        if not queries:
            queries = [prompt.strip(), (title or "").strip()]
        queries = list(dict.fromkeys(query for query in queries if query))[:6]
        references = [
            reference
            for reference in extraction.references
            if any(
                (
                    reference.act_type,
                    reference.date,
                    reference.number,
                    reference.title,
                    reference.raw,
                )
            )
        ]
        return LegalReferenceExtraction(
            references=references[:10],
            search_queries=queries,
        )

    def _split_bases(self, legal_bases: str | None) -> list[str]:
        if not legal_bases:
            return []
        parts = legal_bases.replace("\r", "\n").split("\n")
        result: list[str] = []
        for part in parts:
            for chunk in part.split(";"):
                value = chunk.strip(" .")
                if value:
                    result.append(value)
        return result[:10]
