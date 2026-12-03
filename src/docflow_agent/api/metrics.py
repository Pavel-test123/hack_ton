"""Метрики приложения."""

from typing import Annotated

from fastapi import APIRouter, Depends

from ..api.depends import get_current_user, get_repository
from ..infrastructure.postgres.repositories.document_repository import DocumentRepository

router = APIRouter(tags=["metrics"])


@router.get("/api/v1/metrics")
async def metrics(
    repo: Annotated[DocumentRepository, Depends(get_repository)],
    _user: Annotated[str, Depends(get_current_user)],
) -> dict:
    return {"documents_total": await repo.count()}
