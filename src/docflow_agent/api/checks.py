"""HTTP API проверки PDF-документов."""

from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket
from fastapi.responses import FileResponse, JSONResponse
from starlette.websockets import WebSocketDisconnect

from ..api.depends import (
    get_current_user,
    get_review_store,
    get_review_use_case,
    get_settings_dep,
)
from ..core.config import Settings
from ..core.exceptions.base import AppError
from ..core.exceptions.document_parse_error import DocumentParseError
from ..core.exceptions.review_not_found import ReviewNotFound
from ..core.exceptions.unsupported_document_format import UnsupportedDocumentFormat
from ..core.logger import get_logger
from ..domain.use_cases.review_document import ReviewDocumentUseCase
from ..infrastructure.review.review_store import ReviewStore
from ..schemas.review.review_progress_event import ReviewProgressEvent
from ..schemas.review.review_report import ReviewReport

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/checks", tags=["checks"])


@router.get("/ui", include_in_schema=False)
async def checks_ui() -> FileResponse:
    path = Path(__file__).resolve().parent.parent / "static" / "review.html"
    return FileResponse(path)


@router.post("", response_model=ReviewReport)
async def create_check(
    file: Annotated[UploadFile, File(...)],
    use_case: Annotated[ReviewDocumentUseCase, Depends(get_review_use_case)],
    store: Annotated[ReviewStore, Depends(get_review_store)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    _user: Annotated[str, Depends(get_current_user)],
) -> ReviewReport:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise UnsupportedDocumentFormat()
    data = await file.read()
    if not data:
        raise DocumentParseError("Пустой PDF-файл")
    if len(data) > settings.max_download_bytes:
        raise HTTPException(
            status_code=413,
            detail="PDF превышает допустимый размер",
        )
    report = await use_case.execute(data, source_file=file.filename)
    store.save(report)
    return report


@router.websocket("/ws")
async def check_ws(
    websocket: WebSocket,
    use_case: Annotated[ReviewDocumentUseCase, Depends(get_review_use_case)],
    store: Annotated[ReviewStore, Depends(get_review_store)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    token: Annotated[str | None, Query()] = None,
    filename: Annotated[str | None, Query()] = None,
) -> None:
    if settings.api_token and token != settings.api_token:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    try:
        if not filename or not filename.lower().endswith(".pdf"):
            raise UnsupportedDocumentFormat()
        message = await websocket.receive()
        data = message.get("bytes")
        if not data:
            raise DocumentParseError("Пустой PDF-файл")
        if len(data) > settings.max_download_bytes:
            raise ValueError("PDF превышает допустимый размер")

        async def send_progress(event: ReviewProgressEvent) -> None:
            await websocket.send_json(event.model_dump(mode="json"))

        report = await use_case.execute(
            data,
            source_file=filename,
            progress=send_progress,
        )
        store.save(report)
        await websocket.send_json(
            ReviewProgressEvent(
                stage="done",
                percent=100,
                message="Проверка завершена",
                report=report,
            ).model_dump(mode="json")
        )
    except WebSocketDisconnect:
        return
    except AppError as exc:
        await websocket.send_json(
            ReviewProgressEvent(
                stage="error",
                percent=100,
                message=exc.message,
                error=exc.message,
            ).model_dump(mode="json")
        )
    except ValueError as exc:
        await websocket.send_json(
            ReviewProgressEvent(
                stage="error",
                percent=100,
                message=str(exc),
                error=str(exc),
            ).model_dump(mode="json")
        )
    except Exception:  # noqa: BLE001
        logger.exception("Ошибка WebSocket-проверки")
        await websocket.send_json(
            ReviewProgressEvent(
                stage="error",
                percent=100,
                message="Внутренняя ошибка проверки",
                error="Внутренняя ошибка проверки",
            ).model_dump(mode="json")
        )
    finally:
        await websocket.close()


@router.get("/{review_id}", response_model=ReviewReport)
async def get_check(
    review_id: UUID,
    store: Annotated[ReviewStore, Depends(get_review_store)],
    _user: Annotated[str, Depends(get_current_user)],
) -> ReviewReport:
    report = store.get(review_id)
    if report is None:
        raise ReviewNotFound()
    return report


@router.get("/{review_id}/json")
async def download_check_json(
    review_id: UUID,
    store: Annotated[ReviewStore, Depends(get_review_store)],
    _user: Annotated[str, Depends(get_current_user)],
) -> JSONResponse:
    report = store.get(review_id)
    if report is None:
        raise ReviewNotFound()
    return JSONResponse(
        content=report.model_dump(mode="json"),
        headers={
            "Content-Disposition": f'attachment; filename="review-{review_id}.json"'
        },
    )
