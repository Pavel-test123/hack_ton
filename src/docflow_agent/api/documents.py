"""HTTP API документов."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from ..api.depends import (
    get_analysis_use_case,
    get_ask_document_use_case,
    get_current_user,
    get_repository,
    get_scheduler,
)
from ..core.exceptions.documents import DocumentNotFound
from ..core.scheduler import PeriodicSyncScheduler
from ..domain.analysis.importance_level import ImportanceLevel
from ..domain.analysis.importance_type import ImportanceType
from ..domain.use_cases.analyze_document import AnalyzeDocumentUseCase
from ..domain.use_cases.ask_documents import AskDocumentUseCase
from ..infrastructure.postgres.repositories.document_repository import DocumentRepository
from ..schemas.analysis import AnalysisResult
from ..schemas.document import (
    DocumentDetail,
    DocumentList,
    DocumentTextUpdate,
    SyncResult,
)
from ..schemas.document_answer import DocumentAnswer
from ..schemas.document_question import DocumentQuestion

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


@router.get("", response_model=DocumentList)
async def list_documents(
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    source: str | None = None,
    region: str | None = None,
    importance: ImportanceLevel | None = None,
    importance_type: ImportanceType | None = None,
    q: Annotated[str | None, Query(max_length=500)] = None,
    authority: Annotated[str | None, Query(max_length=512)] = None,
    analysis_status: Annotated[str | None, Query(max_length=32)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> DocumentList:
    documents, total = await repo.list(
        limit=limit,
        offset=offset,
        source=source,
        region=region,
        importance=importance.value if importance else None,
        importance_type=importance_type.value if importance_type else None,
        query=q,
        authority=authority,
        analysis_status=analysis_status,
        date_from=date_from,
        date_to=date_to,
    )
    return DocumentList(items=documents, total=total, limit=limit, offset=offset)


@router.get("/stats")
async def document_stats(
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> dict[str, int]:
    return await repo.statistics()


@router.post("/analyze-pending", response_model=AnalysisResult)
async def analyze_pending_documents(
    use_case: Annotated[AnalyzeDocumentUseCase, Depends(get_analysis_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    force: Annotated[bool, Query()] = False,
) -> AnalysisResult:
    stats = await use_case.analyze_pending(limit=limit, force=force)
    return AnalysisResult(**stats.as_dict())


@router.post("/{document_id}/ask", response_model=DocumentAnswer)
async def ask_document(
    document_id: UUID,
    request: DocumentQuestion,
    use_case: Annotated[AskDocumentUseCase, Depends(get_ask_document_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentAnswer:
    answer = await use_case.ask(
        document_id=document_id,
        question=request.question.strip(),
        history=request.history,
    )
    if answer is None:
        raise DocumentNotFound()
    return answer


@router.post("/{document_id}/analyze", response_model=DocumentDetail)
async def analyze_document(
    document_id: UUID,
    use_case: Annotated[AnalyzeDocumentUseCase, Depends(get_analysis_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentDetail:
    document = await use_case.analyze(document_id)
    if document is None:
        raise DocumentNotFound()
    return DocumentDetail.model_validate(document)


@router.patch("/{document_id}/text", response_model=DocumentDetail)
async def update_document_text(
    document_id: UUID,
    request: DocumentTextUpdate,
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentDetail:
    document = await repo.update_text(document_id, request.text)
    if document is None:
        raise DocumentNotFound()
    return DocumentDetail.model_validate(document)


@router.get("/{document_id}", response_model=DocumentDetail)
async def get_document(
    document_id: UUID,
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> DocumentDetail:
    document = await repo.get(document_id)
    if document is None:
        raise DocumentNotFound()
    return DocumentDetail.model_validate(document)


@router.post("/sync", response_model=SyncResult)
async def sync_documents(
    scheduler: Annotated[PeriodicSyncScheduler, Depends(get_scheduler)],
    _user: Annotated[str, Depends(get_current_user)],
) -> SyncResult:
    stats = await scheduler.trigger()
    return SyncResult(**stats.as_dict())
