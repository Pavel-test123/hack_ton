"""HTTP API проверки PDF-документов."""

import re
from pathlib import Path
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.websockets import WebSocketDisconnect

from ..api.depends import (
    get_current_user,
    get_review_file_store,
    get_review_store,
    get_review_use_case,
    get_settings_dep,
    is_token_valid,
)
from ..core.config import Settings
from ..core.exceptions.base import AppError
from ..core.exceptions.document_parse_error import DocumentParseError
from ..core.exceptions.review_not_found import ReviewNotFound
from ..core.exceptions.unsupported_document_format import UnsupportedDocumentFormat
from ..core.logger import get_logger
from ..domain.use_cases.review_document import ReviewDocumentUseCase
from ..infrastructure.llm.fix_planner import LLMFixPlanner
from ..infrastructure.postgres.models.review import Review
from ..infrastructure.review.fixed_document_builder import FixedDocumentBuilder
from ..infrastructure.review.review_file_store import ReviewFileStore
from ..infrastructure.review.review_store import ReviewStore
from ..infrastructure.review.source_text import extract_source_text
from ..schemas.drafts.draft_type import DraftType
from ..schemas.review.fix_apply_request import FixApplyRequest
from ..schemas.review.fix_plan import FixPlan
from ..schemas.review.fix_request import FixRequest
from ..schemas.review.review_approval_request import ReviewApprovalRequest
from ..schemas.review.review_approval_status import ReviewApprovalStatus
from ..schemas.review.review_counts import ReviewCounts
from ..schemas.review.review_list import ReviewList
from ..schemas.review.review_list_item import ReviewListItem
from ..schemas.review.review_progress_event import ReviewProgressEvent
from ..schemas.review.review_report import ReviewReport
from ..schemas.review.review_status import ReviewStatus

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/checks", tags=["checks"])

_DOCX_MEDIA_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
_FIXED_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def get_fix_planner() -> LLMFixPlanner:
    return LLMFixPlanner()


def _fixed_filename(source_file: str | None) -> tuple[str, str]:
    """Возвращает ASCII-имя и полное имя для Content-Disposition."""
    stem = Path(source_file).stem if source_file else "document"
    raw_name = f"{stem}-fixed.docx"
    ascii_name = _FIXED_NAME_RE.sub("_", raw_name).strip("_") or "document-fixed.docx"
    return ascii_name, raw_name


def _to_list_item(review: Review) -> ReviewListItem:
    return ReviewListItem(
        review_id=review.id,
        created_at=review.created_at,
        status=ReviewStatus(review.status),
        score=review.score,
        counts=ReviewCounts.model_validate(review.counts),
        source_file=review.source_file,
        title=review.title,
        issuer=review.issuer,
        document_type=(
            DraftType(review.document_type) if review.document_type else None
        ),
        approval_status=ReviewApprovalStatus(review.approval_status),
        approval_comment=review.approval_comment,
        approved_at=review.approved_at,
        approved_by=review.approved_by,
        created_by=review.created_by,
    )


@router.get("/ui", include_in_schema=False)
async def checks_ui() -> FileResponse:
    path = Path(__file__).resolve().parent.parent / "static" / "review.html"
    return FileResponse(path)


@router.get("", response_model=ReviewList)
async def list_checks(
    store: Annotated[ReviewStore, Depends(get_review_store)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    _user: Annotated[str, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    status: Annotated[ReviewStatus | None, Query()] = None,
    approval: Annotated[ReviewApprovalStatus | None, Query()] = None,
) -> ReviewList:
    reviews, total = await store.list(
        limit=limit,
        offset=offset,
        status=status.value if status is not None else None,
        approval=approval.value if approval is not None else None,
    )
    return ReviewList(
        items=[_to_list_item(review) for review in reviews],
        total=total,
        limit=limit,
        offset=offset,
        retention_days=(
            settings.review_retention_days if settings.retention_enabled else 0
        ),
    )


@router.post("", response_model=ReviewReport)
async def create_check(
    file: Annotated[UploadFile, File(...)],
    use_case: Annotated[ReviewDocumentUseCase, Depends(get_review_use_case)],
    store: Annotated[ReviewStore, Depends(get_review_store)],
    files: Annotated[ReviewFileStore, Depends(get_review_file_store)],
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
    await files.save_source(report.review_id, data)
    await store.save(report, created_by=_user)
    return report


@router.websocket("/ws")
async def check_ws(
    websocket: WebSocket,
    token: Annotated[str | None, Query()] = None,
    filename: Annotated[str | None, Query()] = None,
) -> None:
    container = getattr(websocket.app.state, "container", None)
    if container is None:
        await websocket.close(code=1011)
        return

    settings = await container.get(Settings)
    use_case = await container.get(ReviewDocumentUseCase)
    store = await container.get(ReviewStore)
    files = ReviewFileStore(settings.review_storage_dir)

    if not is_token_valid(settings, token):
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
        await files.save_source(report.review_id, data)
        await store.save(report, created_by="api-user")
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


@router.post("/{review_id}/fix", response_model=FixPlan)
async def fix_check(
    review_id: UUID,
    store: Annotated[ReviewStore, Depends(get_review_store)],
    planner: Annotated[LLMFixPlanner, Depends(get_fix_planner)],
    _user: Annotated[str, Depends(get_current_user)],
    payload: FixRequest | None = None,
) -> FixPlan:
    report = await store.get(review_id)
    if report is None:
        raise ReviewNotFound()
    return await planner.plan(
        report,
        payload.instruction if payload is not None else None,
    )


@router.post("/{review_id}/fix/apply")
async def apply_fix(
    review_id: UUID,
    payload: FixApplyRequest,
    store: Annotated[ReviewStore, Depends(get_review_store)],
    files: Annotated[ReviewFileStore, Depends(get_review_file_store)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    _user: Annotated[str, Depends(get_current_user)],
) -> Response:
    report = await store.get(review_id)
    if report is None:
        raise ReviewNotFound()

    source = await files.read_source(review_id)
    if source is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "Оригинал проверки не сохранён. Загрузите PDF повторно, "
                "чтобы скачать исправленную версию."
            ),
        )

    text = await extract_source_text(source, settings)
    data, applied = FixedDocumentBuilder().build(
        text,
        source_file=report.document.metadata.source_file,
        items=payload.items,
    )
    await files.save_fixed(review_id, data)

    ascii_name, raw_name = _fixed_filename(
        report.document.metadata.source_file
    )
    disposition = (
        f'attachment; filename="{ascii_name}"; '
        f"filename*=UTF-8''{quote(raw_name)}"
    )
    return Response(
        content=data,
        media_type=_DOCX_MEDIA_TYPE,
        headers={
            "Content-Disposition": disposition,
            "X-Applied-Fixes": str(applied),
        },
    )


@router.get("/{review_id}", response_model=ReviewReport)
async def get_check(
    review_id: UUID,
    store: Annotated[ReviewStore, Depends(get_review_store)],
    _user: Annotated[str, Depends(get_current_user)],
) -> ReviewReport:
    report = await store.get(review_id)
    if report is None:
        raise ReviewNotFound()
    return report


@router.patch("/{review_id}/approval", response_model=ReviewListItem)
async def set_check_approval(
    review_id: UUID,
    request: ReviewApprovalRequest,
    store: Annotated[ReviewStore, Depends(get_review_store)],
    user: Annotated[str, Depends(get_current_user)],
) -> ReviewListItem:
    review = await store.set_approval(
        review_id,
        status=request.status.value,
        comment=request.comment,
        actor=user,
    )
    if review is None:
        raise ReviewNotFound()
    return _to_list_item(review)


@router.get("/{review_id}/json")
async def download_check_json(
    review_id: UUID,
    store: Annotated[ReviewStore, Depends(get_review_store)],
    _user: Annotated[str, Depends(get_current_user)],
) -> JSONResponse:
    report = await store.get(review_id)
    if report is None:
        raise ReviewNotFound()
    return JSONResponse(
        content=report.model_dump(mode="json"),
        headers={
            "Content-Disposition": f'attachment; filename="review-{review_id}.json"'
        },
    )
