"""Удаление отчётов и черновиков старше срока хранения."""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete

from ...core.config import Settings
from ...core.logger import get_logger
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.models.draft import Draft
from ...infrastructure.postgres.models.review import Review
from .retention_stats import RetentionStats

logger = get_logger(__name__)


class CleanupExpiredDataUseCase:
    """Чистит историю проверок и сгенерированные PDF по настройкам."""

    def __init__(self, database: Database, settings: Settings) -> None:
        self._database = database
        self._settings = settings

    async def execute(self) -> RetentionStats:
        stats = RetentionStats()
        if not self._settings.retention_enabled:
            stats.finished_at = datetime.now(UTC)
            return stats

        now = datetime.now(UTC)
        review_cutoff = now - timedelta(days=self._settings.review_retention_days)
        draft_cutoff = now - timedelta(days=self._settings.draft_retention_days)
        paths: list[str] = []

        async with self._database.session() as session:
            review_result = await session.execute(
                delete(Review)
                .where(Review.created_at < review_cutoff)
                .returning(Review.id)
            )
            stats.reviews_deleted = len(review_result.scalars().all())

            draft_result = await session.execute(
                delete(Draft)
                .where(Draft.created_at < draft_cutoff)
                .returning(Draft.id, Draft.pdf_path)
            )
            draft_rows = draft_result.all()
            stats.drafts_deleted = len(draft_rows)
            paths = [row.pdf_path for row in draft_rows if row.pdf_path]

        for path in paths:
            try:
                await asyncio.to_thread(Path(path).unlink, missing_ok=True)
                stats.files_deleted += 1
            except OSError:
                logger.exception("Не удалось удалить файл черновика %s", path)

        stats.finished_at = datetime.now(UTC)
        return stats
