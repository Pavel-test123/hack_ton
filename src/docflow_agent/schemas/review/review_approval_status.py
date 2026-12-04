"""Статус подтверждения проверки человеком."""

from enum import StrEnum


class ReviewApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
