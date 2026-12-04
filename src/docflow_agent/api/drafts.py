"""HTTP API генерации проектов правовых актов."""

import asyncio
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket
from fastapi.responses import FileResponse
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from ..api.depends import (
    get_current_user,
    get_draft_catalog,
    get_draft_docx_renderer,
    get_draft_pdf_renderer,
    get_draft_readiness_checker,
    get_draft_repository,
    get_draft_subtype_catalog,
    get_extract_draft_example_use_case,
    get_generate_draft_use_case,
    get_generate_press_release_use_case,
    get_press_release_repository,
    get_revise_draft_use_case,
    get_settings_dep,
    is_token_valid,
)
from ..core.config import Settings
from ..core.exceptions.base import AppError
from ..core.exceptions.drafts import DraftNotFound, DraftRenderError
from ..core.logger import get_logger
from ..domain.drafts.draft_readiness_checker import DraftReadinessChecker
from ..domain.use_cases.extract_draft_example import ExtractDraftExampleUseCase
from ..domain.use_cases.generate_draft import GenerateDraftUseCase
from ..domain.use_cases.generate_press_release import GeneratePressReleaseUseCase
from ..domain.use_cases.revise_draft import ReviseDraftUseCase
from ..infrastructure.drafts.docx_renderer import DraftDocxRenderer
from ..infrastructure.drafts.pdf_renderer import DraftPdfRenderer
from ..infrastructure.drafts.subtype_catalog import DraftSubtypeCatalog
from ..infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ..infrastructure.postgres.models.draft import Draft
from ..infrastructure.postgres.models.press_release import DraftPressRelease
from ..infrastructure.postgres.repositories.draft_repository import DraftRepository
from ..infrastructure.postgres.repositories.press_release_repository import (
    PressReleaseRepository,
)
from ..schemas.drafts.draft_answer_request import DraftAnswerRequest
from ..schemas.drafts.draft_create_request import DraftCreateRequest
from ..schemas.drafts.draft_document import DraftDocument
from ..schemas.drafts.draft_example import DraftExample
from ..schemas.drafts.draft_list import DraftList
from ..schemas.drafts.draft_profile import DraftProfile
from ..schemas.drafts.draft_read import DraftRead
from ..schemas.drafts.draft_revise_request import DraftReviseRequest
from ..schemas.drafts.draft_subtype_summary import DraftSubtypeSummary
from ..schemas.drafts.draft_type import DraftType
from ..schemas.drafts.press_release import PressRelease
from ..schemas.drafts.press_release_read import PressReleaseRead
from ..schemas.drafts.press_release_request import PressReleaseRequest
from ..schemas.drafts.press_release_tone import PressReleaseTone

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/drafts", tags=["drafts"])

_DOCX_MEDIA_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


def _to_read(draft: Draft) -> DraftRead:
    document = DraftDocument.model_validate(draft.payload)
    return DraftRead(
        id=draft.id,
        document_type=DraftType(draft.document_type),
        status=draft.status,
        version=draft.version,
        title=draft.title,
        issuer=draft.issuer or document.issuer,
        payload=document,
        pdf_url=f"/api/v1/drafts/{draft.id}/pdf",
        docx_url=f"/api/v1/drafts/{draft.id}/docx",
        created_at=draft.created_at,
        updated_at=draft.updated_at,
    )


def _to_press_read(
    release: DraftPressRelease,
    draft_version: int,
) -> PressReleaseRead:
    return PressReleaseRead(
        id=release.id,
        draft_id=release.draft_id,
        tone=PressReleaseTone(release.tone),
        payload=PressRelease.model_validate(release.payload),
        source_draft_version=release.source_draft_version,
        is_stale=release.source_draft_version < draft_version,
        created_at=release.created_at,
        updated_at=release.updated_at,
    )


@router.websocket("/ws")
async def drafts_websocket(
    websocket: WebSocket,
    token: Annotated[str | None, Query()] = None,
) -> None:
    """Живая генерация/доработка черновика с прогрессом по этапам."""
    container = getattr(websocket.app.state, "container", None)
    if container is None:
        await websocket.close(code=1011)
        return

    settings = await container.get(Settings)
    if not is_token_valid(settings, token):
        await websocket.close(code=1008)
        return

    await websocket.accept()
    generate_use_case = await container.get(GenerateDraftUseCase)
    revise_use_case = await container.get(ReviseDraftUseCase)

    async def send_progress(stage: str, percent: int, message: str) -> None:
        await websocket.send_json(
            {
                "type": "generation_progress",
                "stage": stage,
                "percent": percent,
                "message": message,
            }
        )

    async def send_error(message: str) -> None:
        await websocket.send_json(
            {
                "type": "generation_error",
                "stage": "error",
                "percent": 100,
                "message": message[:500],
            }
        )

    def answers_from(message: dict[str, Any]) -> dict[str, str] | None:
        answers = message.get("answers")
        if not isinstance(answers, dict):
            return None
        return {str(key): str(value) for key, value in answers.items()}

    try:
        while True:
            message: dict[str, Any] = await websocket.receive_json()
            action = str(message.get("action", "generate")).strip().lower()
            try:
                if action == "ping":
                    await websocket.send_json({"type": "pong"})
                    continue

                if action == "generate":
                    request = DraftCreateRequest.model_validate(
                        message.get("payload") or {}
                    )
                    await websocket.send_json(
                        {"type": "generation_started", "mode": "generate"}
                    )
                    draft = await generate_use_case.execute(
                        request,
                        answers=answers_from(message),
                        progress=send_progress,
                    )
                elif action == "revise":
                    draft_id = UUID(str(message.get("draft_id")))
                    instruction = str(message.get("instruction") or "").strip()
                    if len(instruction) < 3:
                        raise ValueError("Инструкция слишком короткая")
                    await websocket.send_json(
                        {"type": "generation_started", "mode": "revise"}
                    )
                    draft = await revise_use_case.execute(
                        draft_id,
                        instruction=instruction,
                        answers=answers_from(message),
                        progress=send_progress,
                    )
                elif action == "answers":
                    draft_id = UUID(str(message.get("draft_id")))
                    answers = answers_from(message)
                    if not answers:
                        raise ValueError("Нет ответов для применения")
                    await websocket.send_json(
                        {"type": "generation_started", "mode": "answers"}
                    )
                    draft = await revise_use_case.answer(
                        draft_id,
                        answers=answers,
                        progress=send_progress,
                    )
                else:
                    await send_error(f"Неизвестное действие: {action}")
                    continue

                await websocket.send_json(
                    {
                        "type": "generation_done",
                        "stage": "done",
                        "percent": 100,
                        "draft": _to_read(draft).model_dump(mode="json"),
                    }
                )
            except (ValidationError, ValueError) as exc:
                await send_error(str(exc))
            except AppError as exc:
                await send_error(exc.message)
            except Exception:  # noqa: BLE001
                logger.exception("Ошибка WebSocket-генерации черновика")
                await send_error("Внутренняя ошибка генерации")
    except WebSocketDisconnect:
        return
    finally:
        try:
            await websocket.close()
        except RuntimeError:
            pass


@router.get("/ui", include_in_schema=False)
async def drafts_ui() -> FileResponse:
    path = Path(__file__).resolve().parent.parent / "static" / "drafts.html"
    return FileResponse(path)


@router.get("/templates", response_model=list[DraftProfile])
async def list_templates(
    catalog: Annotated[DraftTemplateCatalog, Depends(get_draft_catalog)],
    _user: Annotated[str, Depends(get_current_user)],
) -> list[DraftProfile]:
    return catalog.list_profiles()


@router.get("/templates/subtypes", response_model=list[DraftSubtypeSummary])
async def list_subtypes(
    catalog: Annotated[DraftSubtypeCatalog, Depends(get_draft_subtype_catalog)],
    _user: Annotated[str, Depends(get_current_user)],
    document_type: DraftType | None = None,
) -> list[DraftSubtypeSummary]:
    """Необязательные подтипы шаблонов для выбранного типа акта."""
    if document_type is None:
        return catalog.list_all()
    return catalog.list_for(document_type)


@router.post("/example", response_model=DraftExample)
async def upload_draft_example(
    file: Annotated[UploadFile, File(...)],
    use_case: Annotated[
        ExtractDraftExampleUseCase,
        Depends(get_extract_draft_example_use_case),
    ],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DraftExample:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Не указано имя файла")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Пустой файл примера")
    if len(data) > settings.max_download_bytes:
        raise HTTPException(status_code=413, detail="Пример превышает допустимый размер")
    return await use_case.execute(data, file.filename)


@router.post("", response_model=DraftRead)
async def create_draft(
    payload: DraftCreateRequest,
    use_case: Annotated[GenerateDraftUseCase, Depends(get_generate_draft_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DraftRead:
    draft = await use_case.execute(payload)
    return _to_read(draft)


@router.get("", response_model=DraftList)
async def list_drafts(
    repo: Annotated[DraftRepository, Depends(get_draft_repository)],
    _user: Annotated[str, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    document_type: DraftType | None = None,
    status: str | None = None,
) -> DraftList:
    drafts, total = await repo.list(
        limit=limit,
        offset=offset,
        document_type=document_type.value if document_type else None,
        status=status,
    )
    return DraftList(
        items=[_to_read(draft) for draft in drafts],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{draft_id}", response_model=DraftRead)
async def get_draft(
    draft_id: UUID,
    repo: Annotated[DraftRepository, Depends(get_draft_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DraftRead:
    draft = await repo.get(draft_id)
    if draft is None:
        raise DraftNotFound()
    return _to_read(draft)


@router.patch("/{draft_id}", response_model=DraftRead)
async def revise_draft(
    draft_id: UUID,
    payload: DraftReviseRequest,
    use_case: Annotated[ReviseDraftUseCase, Depends(get_revise_draft_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DraftRead:
    draft = await use_case.execute(draft_id, instruction=payload.instruction)
    return _to_read(draft)


@router.post("/{draft_id}/answers", response_model=DraftRead)
async def answer_draft_questions(
    draft_id: UUID,
    payload: DraftAnswerRequest,
    use_case: Annotated[ReviseDraftUseCase, Depends(get_revise_draft_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DraftRead:
    draft = await use_case.answer(draft_id, answers=payload.answers)
    return _to_read(draft)


@router.get(
    "/{draft_id}/press-releases",
    response_model=list[PressReleaseRead],
)
async def list_press_releases(
    draft_id: UUID,
    repo: Annotated[
        PressReleaseRepository,
        Depends(get_press_release_repository),
    ],
    draft_repo: Annotated[DraftRepository, Depends(get_draft_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> list[PressReleaseRead]:
    draft = await draft_repo.get(draft_id)
    if draft is None:
        raise DraftNotFound()
    releases = await repo.list_by_draft(draft_id)
    return [_to_press_read(release, draft.version) for release in releases]


@router.post(
    "/{draft_id}/press-releases",
    response_model=PressReleaseRead,
)
async def generate_press_release(
    draft_id: UUID,
    payload: PressReleaseRequest,
    use_case: Annotated[
        GeneratePressReleaseUseCase,
        Depends(get_generate_press_release_use_case),
    ],
    _user: Annotated[str, Depends(get_current_user)],
) -> PressReleaseRead:
    release, draft_version = await use_case.execute(
        draft_id,
        tone=payload.tone,
        instruction=payload.instruction,
    )
    return _to_press_read(release, draft_version)


@router.get("/{draft_id}/pdf")
async def download_draft_pdf(
    draft_id: UUID,
    repo: Annotated[DraftRepository, Depends(get_draft_repository)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    renderer: Annotated[
        DraftPdfRenderer,
        Depends(get_draft_pdf_renderer),
    ],
    readiness: Annotated[
        DraftReadinessChecker,
        Depends(get_draft_readiness_checker),
    ],
    _user: Annotated[str, Depends(get_current_user)],
) -> FileResponse:
    draft = await repo.get(draft_id)
    if draft is None:
        raise DraftNotFound()

    path = Path(draft.pdf_path) if draft.pdf_path else None
    if path is None or not path.exists():
        try:
            document = DraftDocument.model_validate(draft.payload)
        except ValidationError as exc:
            raise DraftRenderError(
                "Не удалось восстановить проект для PDF"
            ) from exc
        path = (settings.draft_storage_dir / f"{draft.id}.pdf").resolve()
        await asyncio.to_thread(
            renderer.render,
            document,
            path,
            requires_revision=not readiness.is_renderable(document),
        )
        await repo.set_pdf_path(draft_id, str(path))

    return FileResponse(
        path=path,
        media_type="application/pdf",
        filename=f"{draft.document_type}-{draft.id}.pdf",
    )


@router.get("/{draft_id}/docx")
async def download_draft_docx(
    draft_id: UUID,
    repo: Annotated[DraftRepository, Depends(get_draft_repository)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    renderer: Annotated[
        DraftDocxRenderer,
        Depends(get_draft_docx_renderer),
    ],
    readiness: Annotated[
        DraftReadinessChecker,
        Depends(get_draft_readiness_checker),
    ],
    _user: Annotated[str, Depends(get_current_user)],
) -> FileResponse:
    draft = await repo.get(draft_id)
    if draft is None:
        raise DraftNotFound()

    try:
        document = DraftDocument.model_validate(draft.payload)
    except ValidationError as exc:
        raise DraftRenderError(
            "Не удалось восстановить проект для Word"
        ) from exc

    path = (settings.draft_storage_dir / f"{draft.id}.docx").resolve()
    await asyncio.to_thread(
        renderer.render,
        document,
        path,
        requires_revision=not readiness.is_renderable(document),
    )
    return FileResponse(
        path=path,
        media_type=_DOCX_MEDIA_TYPE,
        filename=f"{draft.document_type}-{draft.id}.docx",
    )
