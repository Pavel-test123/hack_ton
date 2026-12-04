"""Сборка FastAPI-приложения.

Модульного ``app`` нет — только фабрика ``create_app``.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api.auth import router as auth_router
from .api.checks import router as checks_router
from .api.documents import router as documents_router
from .api.drafts import router as drafts_router
from .api.errors import register_exception_handlers
from .api.health_check.health_check_router import router as health_router
from .api.metrics import router as metrics_router
from .api.search import router as search_router
from .api.ws import router as ws_router
from .core.config import Settings, get_settings
from .core.logger import get_logger, setup_logging
from .core.providers.setup import make_async_container
from .core.retention_scheduler import PeriodicRetentionScheduler
from .core.scheduler import PeriodicSyncScheduler

logger = get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        container = make_async_container(settings)
        app.state.container = container

        scheduler: PeriodicSyncScheduler = await container.get(PeriodicSyncScheduler)
        retention: PeriodicRetentionScheduler = await container.get(
            PeriodicRetentionScheduler
        )
        await scheduler.start()
        await retention.start()
        logger.info("Приложение %s запущено", settings.app_name)
        try:
            yield
        finally:
            await retention.stop()
            await scheduler.stop()
            await container.close()
            logger.info("Приложение остановлено")

    app = FastAPI(
        title="DocFlow Agent",
        description="ИИ-агент для внутреннего документооборота",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(documents_router)
    app.include_router(drafts_router)
    app.include_router(checks_router)
    app.include_router(search_router)
    app.include_router(metrics_router)
    app.include_router(ws_router)

    static_dir = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    @app.get("/login", include_in_schema=False)
    async def login_page() -> FileResponse:
        return FileResponse(static_dir / "login.html")

    return app
