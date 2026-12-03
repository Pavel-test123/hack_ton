"""Полнотекстовый поиск по документам."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from ..api.depends import get_current_user, get_repository
from ..infrastructure.postgres.repositories.document_repository import DocumentRepository
from ..schemas.search import SearchResponse

router = APIRouter(prefix="/api/v1/search", tags=["search"])


@router.get("", response_model=SearchResponse)
async def search_documents(
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
    q: Annotated[str, Query(min_length=2, max_length=500)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> SearchResponse:
    documents = await repo.search(q, limit=limit)
    return SearchResponse(query=q, total=len(documents), items=documents)
