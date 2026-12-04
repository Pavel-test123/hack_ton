"""Сценарий анализа документа: важность и сводка."""

from datetime import UTC, datetime
from uuid import UUID

from pydantic import ValidationError

from ...core.config import Settings
from ...core.exceptions.llm_error import LLMError
from ...core.logger import get_logger
from ...infrastructure.llm.document_analyzer import LLMDocumentAnalyzer
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.models.document import Document
from ...infrastructure.postgres.repositories.document_repository import DocumentRepository
from ..analysis.document_analysis import DocumentAnalysis
from ..analysis.heuristic_document_analyzer import HeuristicDocumentAnalyzer
from .analysis_stats import AnalysisStats

logger = get_logger(__name__)


class AnalyzeDocumentUseCase:
    """Определяет важность и строит сводку для одного или всех документов."""

    def __init__(
        self,
        database: Database,
        settings: Settings,
        heuristic: HeuristicDocumentAnalyzer,
        llm: LLMDocumentAnalyzer,
    ) -> None:
        self._database = database
        self._settings = settings
        self._heuristic = heuristic
        self._llm = llm

    async def analyze(self, document_id: UUID) -> Document | None:
        """Анализирует документ и сохраняет результат."""
        async with self._database.session() as session:
            repository = DocumentRepository(session)
            document = await repository.get(document_id)
            if document is None:
                return None

            analysis = await self._build_analysis(document)
            return await repository.save_analysis(document_id, analysis)

    async def analyze_pending(
        self,
        *,
        limit: int = 100,
        force: bool = False,
    ) -> AnalysisStats:
        """Обрабатывает документы без анализа или все при force=True."""
        stats = AnalysisStats()
        async with self._database.session() as session:
            documents = await DocumentRepository(session).list_for_analysis(
                limit=limit,
                force=force,
            )
        stats.processed = len(documents)

        for document in documents:
            try:
                result = await self.analyze(document.id)
                if result is None:
                    stats.skipped += 1
                else:
                    stats.analyzed += 1
            except Exception as exc:  # noqa: BLE001
                logger.exception("Ошибка анализа документа %s", document.external_id)
                stats.fail(f"{document.external_id}: {exc}")
                await self._mark_failed(document.id, str(exc))

        stats.finished_at = datetime.now(UTC)
        return stats

    async def _build_analysis(self, document: Document) -> DocumentAnalysis:
        text = document.text or ""
        analysis: DocumentAnalysis | None = None
        if (
            self._settings.llm_enabled
            and self._settings.llm_api_key
            and (text.strip() or document.title.strip())
        ):
            try:
                analysis = await self._llm.analyze(
                    title=document.title,
                    text=text,
                    doc_type=document.doc_type,
                    authority=document.authority,
                    region=document.region,
                )
            except (LLMError, ValidationError) as exc:
                logger.warning(
                    "LLM-анализ не удался для %s, использую правила: %s",
                    document.external_id,
                    exc,
                )

        if analysis is None:
            analysis = self._heuristic.analyze(
                title=document.title,
                text=text,
                doc_type=document.doc_type,
                authority=document.authority,
                region=document.region,
            )

        return analysis

    async def _mark_failed(self, document_id: UUID, error: str) -> None:
        try:
            async with self._database.session() as session:
                await DocumentRepository(session).mark_analysis_failed(
                    document_id,
                    error,
                )
        except Exception:  # noqa: BLE001
            logger.exception("Не удалось сохранить статус failed для %s", document_id)
