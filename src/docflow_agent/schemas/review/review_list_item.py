"""Краткая карточка сохранённой проверки для списка истории."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from ..drafts.draft_type import DraftType
from .review_approval_status import ReviewApprovalStatus
from .review_counts import ReviewCounts
from .review_status import ReviewStatus


class ReviewListItem(BaseModel):
    """Метаданные отчёта без полного дерева находок."""

    review_id: UUID
    created_at: datetime
    status: ReviewStatus
    score: int = Field(default=0, ge=0, le=100)
    counts: ReviewCounts = Field(default_factory=ReviewCounts)
    source_file: str | None = None
    title: str | None = None
    issuer: str | None = None
    document_type: DraftType | None = None
    approval_status: ReviewApprovalStatus = ReviewApprovalStatus.PENDING
    approval_comment: str | None = None
    approved_at: datetime | None = None
    approved_by: str | None = None
    created_by: str | None = None
