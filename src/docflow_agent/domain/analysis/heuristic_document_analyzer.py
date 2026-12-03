"""Анализ документа без обращения к языковой модели."""

import re

from .document_analysis import DocumentAnalysis
from .importance_classifier import ImportanceClassifier
from .text_summarizer import TextSummarizer

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
_SPACE_RE = re.compile(r"\s+")


class HeuristicDocumentAnalyzer:
    """Собирает важность и сводку из детерминированных правил."""

    def __init__(
        self,
        classifier: ImportanceClassifier,
        summarizer: TextSummarizer,
    ) -> None:
        self._classifier = classifier
        self._summarizer = summarizer

    def analyze(
        self,
        *,
        title: str,
        text: str | None,
        doc_type: str | None = None,
        authority: str | None = None,
        region: str | None = None,
    ) -> DocumentAnalysis:
        assessment = self._classifier.classify(
            title=title,
            text=text,
            doc_type=doc_type,
            authority=authority,
            region=region,
        )
        detailed = self._summarizer.summarize(text, title=title)
        if not detailed:
            detailed = title
        short = self._short_summary(detailed, title=title)
        return DocumentAnalysis(
            importance=assessment.level,
            importance_score=assessment.score,
            importance_type=assessment.importance_type,
            importance_reason=assessment.reason,
            summary=short,
            short_summary=short,
            detailed_summary=detailed,
            method="heuristic",
        )

    def _short_summary(self, detailed: str, *, title: str) -> str:
        normalized = _SPACE_RE.sub(" ", detailed or title).strip()
        sentences = [part.strip() for part in _SENTENCE_RE.split(normalized) if part.strip()]
        short = " ".join(sentences[:2]) if sentences else title
        if len(short) > 300:
            short = short[:297].rstrip()
            if " " in short:
                short = short.rsplit(" ", 1)[0]
            short += "..."
        return short
