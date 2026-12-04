"""WebSocket для живого запуска синхронизации и анализа."""

import asyncio
from datetime import UTC, datetime
from typing import Any

from dishka import AsyncContainer
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..core.config import Settings
from ..core.logger import get_logger
from ..core.token_service import TokenService
from ..domain.use_cases.analyze_document import AnalyzeDocumentUseCase
from ..domain.use_cases.ingest_document import IngestDocumentUseCase
from ..infrastructure.postgres.database import Database
from ..infrastructure.postgres.repositories.document_repository import DocumentRepository

logger = get_logger(__name__)

router = APIRouter()
_analysis_lock = asyncio.Lock()


def _is_authorized(
    settings: Settings,
    token: str | None,
    token_service: TokenService | None = None,
) -> bool:
    if token_service is not None:
        return token_service.resolve(token) is not None
    if not settings.api_token:
        return True
    return token == settings.api_token


async def _send_stats(websocket: WebSocket, container: AsyncContainer) -> None:
    database = await container.get(Database)
    async with database.session() as session:
        repository = DocumentRepository(session)
        total = await repository.count()
        importance = await repository.importance_counts()
    await websocket.send_json(
        {
            "type": "stats",
            "total": total,
            "importance": importance,
            "timestamp": datetime.now(UTC).isoformat(),
        }
    )


async def _run_analysis(
    websocket: WebSocket,
    container: AsyncContainer,
    *,
    limit: int,
) -> None:
    if _analysis_lock.locked():
        await websocket.send_json(
            {"type": "busy", "message": "Анализ уже выполняется в другом соединении"}
        )
        return

    async with _analysis_lock:
        database = await container.get(Database)
        use_case = await container.get(AnalyzeDocumentUseCase)
        async with database.session() as session:
            documents = await DocumentRepository(session).list_pending_analysis(limit=limit)

        total = len(documents)
        await websocket.send_json(
            {
                "type": "analysis_started",
                "total": total,
                "limit": limit,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )

        analyzed = 0
        failed = 0
        for document in documents:
            try:
                result = await use_case.analyze(document.id)
                if result is None:
                    continue
                analyzed += 1
                await websocket.send_json(
                    {
                        "type": "analysis_progress",
                        "processed": analyzed,
                        "total": total,
                        "external_id": result.external_id,
                        "title": result.title,
                        "importance": result.importance,
                        "importance_score": result.importance_score,
                        "importance_type": result.importance_type,
                    }
                )
            except Exception as exc:  # noqa: BLE001
                failed += 1
                logger.exception("Ошибка WebSocket-анализа %s", document.external_id)
                await websocket.send_json(
                    {
                        "type": "analysis_error",
                        "external_id": document.external_id,
                        "message": str(exc)[:300],
                    }
                )

        await websocket.send_json(
            {
                "type": "analysis_finished",
                "analyzed": analyzed,
                "failed": failed,
                "total": total,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )
        await _send_stats(websocket, container)
        await websocket.send_json({"type": "documents_updated"})


async def _run_sync(websocket: WebSocket, container: AsyncContainer) -> None:
    await websocket.send_json(
        {"type": "sync_started", "timestamp": datetime.now(UTC).isoformat()}
    )
    use_case = await container.get(IngestDocumentUseCase)
    stats = await use_case.sync()
    await websocket.send_json({"type": "sync_finished", "stats": stats.as_dict()})
    await _send_stats(websocket, container)
    await _run_analysis(websocket, container, limit=100)


@router.websocket("/api/v1/ws")
async def documents_websocket(websocket: WebSocket) -> None:
    await websocket.accept()
    container = getattr(websocket.app.state, "container", None)
    if container is None:
        await websocket.close(code=1011)
        return

    settings = await container.get(Settings)
    try:
        token_service = await container.get(TokenService)
    except LookupError:
        token_service = None
    token = websocket.query_params.get("token") or websocket.headers.get("x-api-token")
    if not _is_authorized(settings, token, token_service):
        await websocket.close(code=1008)
        return

    await websocket.send_json(
        {
            "type": "connected",
            "app": settings.app_name,
            "timestamp": datetime.now(UTC).isoformat(),
        }
    )
    await _send_stats(websocket, container)

    try:
        while True:
            message: dict[str, Any] = await websocket.receive_json()
            action = str(message.get("action", "")).strip().lower()
            if action == "ping":
                await websocket.send_json({"type": "pong"})
            elif action == "stats":
                await _send_stats(websocket, container)
            elif action == "sync":
                await _run_sync(websocket, container)
            elif action == "analyze":
                limit = int(message.get("limit", 100))
                await _run_analysis(websocket, container, limit=max(1, min(limit, 500)))
            else:
                await websocket.send_json(
                    {
                        "type": "error",
                        "message": f"Неизвестное действие: {action or '<пусто>'}",
                    }
                )
    except WebSocketDisconnect:
        logger.info("WebSocket-клиент отключился")
    except Exception as exc:  # noqa: BLE001
        logger.exception("Ошибка WebSocket")
        try:
            await websocket.send_json({"type": "error", "message": str(exc)[:300]})
        except Exception:  # noqa: BLE001
            pass
