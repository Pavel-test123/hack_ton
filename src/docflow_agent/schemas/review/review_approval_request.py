"""Запрос подтверждения или отклонения проверки."""

from pydantic import BaseModel, Field

from .review_approval_status import ReviewApprovalStatus


class ReviewApprovalRequest(BaseModel):
    status: ReviewApprovalStatus
    comment: str | None = Field(default=None, max_length=2000)
