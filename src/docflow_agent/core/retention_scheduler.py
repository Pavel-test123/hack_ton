"""Периодическая очистка устаревших отчётов и черновиков."""

import asyncio

from ..domain.use_cases.cleanup_expired_data import CleanupExpiredDataUseCase
from ..domain.use_cases.retention_stats import RetentionStats
from .logger import get_logger

logger = get_logger(__name__)


class PeriodicRetentionScheduler:
    """Раз в сутки удаляет данные старше настроенного срока."""

    def __init__(
        self,
        use_case: CleanupExpiredDataUseCase,
        interval_seconds: int,
        *,
        run_on_start: bool = True,
    ) -> None:
        self._use_case = use_case
        self._interval = max(300, interval_seconds)
        self._run_on_start = run_on_start
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def trigger(self) -> RetentionStats:
        return await self._use_case.execute()

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(
            self._loop(),
            name="retention-cleanup",
        )
        logger.info(
            "Планировщик очистки запущен, интервал %s сек.",
            self._interval,
        )

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Планировщик очистки остановлен")

    async def _loop(self) -> None:
        if not self._run_on_start:
            await self._sleep(self._interval)
        while not self._stop_event.is_set():
            try:
                stats = await self.trigger()
                logger.info(
                    "Очистка: отчётов %s, черновиков %s, файлов %s",
                    stats.reviews_deleted,
                    stats.drafts_deleted,
                    stats.files_deleted,
                )
            except Exception:  # noqa: BLE001
                logger.exception("Ошибка фоновой очистки данных")
            await self._sleep(self._interval)

    async def _sleep(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self._stop_event.wait(), timeout=seconds)
        except TimeoutError:
            pass
