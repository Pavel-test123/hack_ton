"""Периодический запуск синхронизации документов."""

import asyncio

from ..domain.use_cases.ingest_document import IngestDocumentUseCase
from ..domain.use_cases.sync_stats import SyncStats
from .logger import get_logger

logger = get_logger(__name__)


class PeriodicSyncScheduler:
    """Раз в ``interval_seconds`` проверяет, не появились ли новые документы."""

    def __init__(
        self,
        use_case: IngestDocumentUseCase,
        interval_seconds: int,
        *,
        run_on_start: bool = True,
    ) -> None:
        self._use_case = use_case
        self._interval = max(60, interval_seconds)
        self._run_on_start = run_on_start
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()
        self._lock = asyncio.Lock()
        self._last_stats: SyncStats | None = None

    @property
    def last_stats(self) -> SyncStats | None:
        return self._last_stats

    async def trigger(self) -> SyncStats:
        async with self._lock:
            self._last_stats = await self._use_case.sync()
            return self._last_stats

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop(), name="document-sync")
        logger.info("Планировщик синхронизации запущен, интервал %s сек.", self._interval)

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Планировщик синхронизации остановлен")

    async def _loop(self) -> None:
        if not self._run_on_start:
            await self._sleep(self._interval)
        while not self._stop_event.is_set():
            try:
                await self.trigger()
            except Exception:  # noqa: BLE001
                logger.exception("Ошибка фоновой синхронизации")
            await self._sleep(self._interval)

    async def _sleep(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self._stop_event.wait(), timeout=seconds)
        except TimeoutError:
            pass
