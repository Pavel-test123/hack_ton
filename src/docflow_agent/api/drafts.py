"""HTTP API генерации проектов правовых актов."""

from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse

from ..api.depends import (
    get_current_user,
    get_draft_catalog,
    get_draft_repository,
    get_generate_draft_use_case,
    get_revise_draft_use_case,
)
from ..core.exceptions.drafts import DraftNotFound
from ..domain.use_cases.generate_draft import GenerateDraftUseCase
from ..domain.use_cases.revise_draft import ReviseDraftUseCase
from ..infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ..infrastructure.postgres.models.draft import Draft
from ..infrastructure.postgres.repositories.draft_repository import DraftRepository
from ..schemas.drafts.draft_answer_request import DraftAnswerRequest
from ..schemas.drafts.draft_create_request import DraftCreateRequest
from ..schemas.drafts.draft_document import DraftDocument
from ..schemas.drafts.draft_list import DraftList
from ..schemas.drafts.draft_profile import DraftProfile
from ..schemas.drafts.draft_read import DraftRead
from ..schemas.drafts.draft_revise_request import DraftReviseRequest
from ..schemas.drafts.draft_type import DraftType

router = APIRouter(prefix="/api/v1/drafts", tags=["drafts"])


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
        pdf_url=f"/api/v1/drafts/{draft.id}/pdf" if draft.pdf_path else None,
        created_at=draft.created_at,
        updated_at=draft.updated_at,
    )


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


@router.get("/{draft_id}/pdf")
async def download_draft_pdf(
    draft_id: UUID,
    repo: Annotated[DraftRepository, Depends(get_draft_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> FileResponse:
    draft = await repo.get(draft_id)
    if draft is None or not draft.pdf_path:
        raise DraftNotFound()
    path = Path(draft.pdf_path)
    if not path.exists():
        raise DraftNotFound()
    return FileResponse(
        path=path,
        media_type="application/pdf",
        filename=f"{draft.document_type}-{draft.id}.pdf",
    )
