"""Анализ документа через LLM с проверкой JSON-ответа."""

import re

from ...core.config import Settings
from ...core.exceptions.llm_error import LLMError
from ...domain.analysis.document_analysis import DocumentAnalysis
from ...domain.analysis.importance_level import ImportanceLevel
from .analysis_payload import LLMAnalysisPayload
from .client import LLMClient
from .prompts.document_analysis import (
    DOCUMENT_ANALYSIS_SYSTEM_PROMPT,
    build_document_analysis_prompt,
)

_TOKEN_RE = re.compile(r"[а-яёa-z0-9]{5,}")


class LLMDocumentAnalyzer:
    """Оценивает важность по критериям и делает две сводки."""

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

        score = payload.dimensions.total()
        level = ImportanceLevel.from_score(score)
        reason = (
            f"{payload.importance_reason} | {payload.dimensions.as_reason()} | total={score}"
        )

        if level is ImportanceLevel.CRITICAL:
            if self._has_evidence(payload.critical_evidence, title, text):
                reason += " | critical подтверждён цитатами"
            else:
                level = ImportanceLevel.IMPORTANT
                score = min(score, 84)
                reason += " | critical понижен: нет подтверждённых цитат"

        return DocumentAnalysis(
            importance=level,
            importance_score=score,
            importance_type=payload.importance_type,
            importance_reason=reason[:2000],
            summary=short_summary,
            short_summary=short_summary,
            detailed_summary=detailed_summary,
            method="llm",
        )

    @staticmethod
    def _has_evidence(evidence: list[str], title: str, text: str | None) -> bool:
        source = " ".join((title, text or "")).lower()
        normalized_source = " ".join(source.split())
        source_tokens = set(_TOKEN_RE.findall(normalized_source))
        for quote in evidence:
            normalized = " ".join(quote.lower().split()).strip()
            if len(normalized) >= 8 and normalized in normalized_source:
                return True
            tokens = set(_TOKEN_RE.findall(normalized))
            if len(tokens) >= 2 and len(tokens & source_tokens) / len(tokens) >= 0.5:
                return True
        return False
