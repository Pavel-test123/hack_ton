"""Анализ документа через LLM с проверкой JSON-ответа."""

from ...core.config import Settings
from ...core.exceptions.llm_error import LLMError
from ...domain.analysis.document_analysis import DocumentAnalysis
from .analysis_payload import LLMAnalysisPayload
from .client import LLMClient
from .prompts.document_analysis import (
    DOCUMENT_ANALYSIS_SYSTEM_PROMPT,
    build_document_analysis_prompt,
)


class LLMDocumentAnalyzer:
    """Делает важность и две сводки через LLM и проверяет структуру."""

    def __init__(self, client: LLMClient, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def analyze(
        self,
        *,
        title: str,
        text: str | None,
        doc_type: str | None = None,
        authority: str | None = None,
        region: str | None = None,
    ) -> DocumentAnalysis:
        truncated = (text or "")[: self._settings.analysis_max_text_chars]
        text_available = bool(truncated.strip())

        raw = await self._client.complete_json(
            system_prompt=DOCUMENT_ANALYSIS_SYSTEM_PROMPT,
            user_prompt=build_document_analysis_prompt(
                title=title,
                text=truncated,
                doc_type=doc_type,
                authority=authority,
                region=region,
                text_available=text_available,
            ),
        )
        payload = LLMAnalysisPayload.model_validate(raw)
        short_summary = payload.short_summary.strip()
        detailed_summary = payload.detailed_summary.strip()
        if not short_summary or not detailed_summary:
            raise LLMError("LLM вернула пустую сводку")

        return DocumentAnalysis(
            importance=payload.importance,
            importance_score=payload.importance_score,
            importance_type=payload.importance_type,
            importance_reason=payload.importance_reason,
            summary=short_summary,
            short_summary=short_summary,
            detailed_summary=detailed_summary,
            method="llm",
        )
