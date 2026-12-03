"""HTTP API документов."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from ..api.depends import (
    get_analysis_use_case,
    get_current_user,
    get_repository,
    get_scheduler,
)
from ..core.exceptions.documents import DocumentNotFound
from ..core.scheduler import PeriodicSyncScheduler
from ..domain.analysis.importance_level import ImportanceLevel
from ..domain.analysis.importance_type import ImportanceType
from ..domain.use_cases.analyze_document import AnalyzeDocumentUseCase
from ..infrastructure.postgres.repositories.document_repository import DocumentRepository
from ..schemas.analysis import AnalysisResult
from ..schemas.document import DocumentDetail, DocumentList, SyncResult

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
) -> DocumentList:
    documents, total = await repo.list(
        limit=limit,
        offset=offset,
        source=source,
        region=region,
        importance=importance.value if importance else None,
        importance_type=importance_type.value if importance_type else None,
    )
    return DocumentList(items=documents, total=total, limit=limit, offset=offset)


@router.post("/analyze-pending", response_model=AnalysisResult)
async def analyze_pending_documents(
    use_case: Annotated[AnalyzeDocumentUseCase, Depends(get_analysis_use_case)],
    _user: Annotated[str, Depends(get_current_user)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> AnalysisResult:
    stats = await use_case.analyze_pending(limit=limit)
    return AnalysisResult(**stats.as_dict())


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
