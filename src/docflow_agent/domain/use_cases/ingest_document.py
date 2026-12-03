"""Сценарий загрузки новых документов из внешних источников."""

from datetime import UTC, datetime

from ...core.config import Settings
from ...core.logger import get_logger
from ...infrastructure.parsing.govru import GovRuSource
from ...infrastructure.parsing.govru_item import GovRuItem
from ...infrastructure.parsing.models import ParsedDocument
from ...infrastructure.parsing.pravo import PravoSource
from ...infrastructure.parsing.pravo_item import PravoListItem
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.repositories.document_repository import DocumentRepository
from ...infrastructure.storage.local import LocalFileStorage
from .analyze_document import AnalyzeDocumentUseCase
from .sync_stats import SyncStats

logger = get_logger(__name__)


class IngestDocumentUseCase:
    """Скачивает новые документы, извлекает текст и сохраняет в БД."""

    def __init__(
        self,
        database: Database,
        storage: LocalFileStorage,
        pravo: PravoSource,
        govru: GovRuSource,
        settings: Settings,
        analysis: AnalyzeDocumentUseCase | None = None,
    ) -> None:
        self._database = database
        self._storage = storage
        self._pravo = pravo
        self._govru = govru
        self._settings = settings
        self._analysis = analysis

    async def sync(self, *, lookback_days: int | None = None) -> SyncStats:
        stats = SyncStats()
        logger.info("Запуск синхронизации документов")

        try:
            items = await self._pravo.list_new(lookback_days=lookback_days)
            stats.scanned += len(items)
            for item in items:
                await self._ingest_pravo_item(item, stats)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Ошибка синхронизации pravo.gov.ru")
            stats.fail(f"pravo.gov.ru: {exc}")

        if self._settings.govru_enabled:
            try:
                gov_items = await self._govru.list_rss()
                stats.scanned += len(gov_items)
                for item in gov_items:
                    await self._ingest_govru_item(item, stats)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Ошибка синхронизации government.ru")
                stats.fail(f"government.ru: {exc}")

        stats.finished_at = datetime.now(UTC)
        logger.info(
            "Синхронизация завершена: scanned=%s created=%s updated=%s skipped=%s failed=%s",
            stats.scanned,
            stats.created,
            stats.updated,
            stats.skipped,
            stats.failed,
        )
        return stats

    async def _is_known(self, external_id: str) -> bool:
        async with self._database.session() as session:
            return await DocumentRepository(session).exists(external_id)

    async def _save(self, parsed: ParsedDocument, payload: bytes | None, stats: SyncStats) -> None:
        stored = None
        if payload:
            suffix = ".pdf" if parsed.mime_type == "application/pdf" else ".bin"
            try:
                stored = await self._storage.save(
                    parsed.external_id,
                    payload,
                    published=parsed.publish_date or parsed.document_date,
                    suffix=suffix,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Не удалось сохранить файл %s: %s", parsed.external_id, exc)

        async with self._database.session() as session:
            document, created = await DocumentRepository(session).upsert(parsed, stored)

        if created:
            stats.created += 1
            logger.info("+ %s | %s", document.external_id, document.title[:100])
        else:
            stats.updated += 1
            logger.info("~ %s | %s", document.external_id, document.title[:100])

        if self._analysis is not None and self._settings.analysis_enabled:
            try:
                await self._analysis.analyze(document.id)
            except Exception:  # noqa: BLE001
                logger.exception(
                    "Не удалось проанализировать документ %s",
                    document.external_id,
                )

    async def _ingest_pravo_item(self, item: PravoListItem, stats: SyncStats) -> None:
        if await self._is_known(item.eo_number):
            stats.skipped += 1
            return

        try:
            parsed, payload = await self._pravo.fetch_document(item)
            await self._save(parsed, payload, stats)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Не удалось загрузить документ %s", item.eo_number)
            stats.fail(f"{item.eo_number}: {exc}")

    async def _ingest_govru_item(self, item: GovRuItem, stats: SyncStats) -> None:
        external_id = self._govru.external_id_for(item)
        if await self._is_known(external_id):
            stats.skipped += 1
            return

        try:
            parsed, payload = await self._govru.fetch_document(item)
            await self._save(parsed, payload, stats)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Не удалось загрузить документ %s", item.link)
            stats.fail(f"{item.link}: {exc}")
