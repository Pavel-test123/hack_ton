"""Итоговый JSON-отчёт проверки документа."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from .local_document_info import LocalDocumentInfo
from .recommendation import Recommendation
from .reference_info import ReferenceInfo
from .review_counts import ReviewCounts
from .review_coverage import ReviewCoverage
from .review_document import ReviewDocument
from .review_finding import ReviewFinding
from .review_score import ReviewScore
from .review_status import ReviewStatus
from .review_summary import ReviewSummary


class ReviewReport(BaseModel):
    """Контракт между проверками, API и минимальным фронтом."""

    model_config = ConfigDict(extra="ignore")

    schema_version: str = "0.1.0"
    review_id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    status: ReviewStatus = ReviewStatus.NEEDS_WORK
    summary: str | None = None
    document_summary: ReviewSummary = Field(default_factory=ReviewSummary)
    document: ReviewDocument = Field(default_factory=ReviewDocument)
    scores: ReviewScore = Field(default_factory=ReviewScore)
    counts: ReviewCounts = Field(default_factory=ReviewCounts)
    findings: list[ReviewFinding] = Field(default_factory=list)
    references: list[ReferenceInfo] = Field(default_factory=list)
    local_documents: list[LocalDocumentInfo] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    coverage: ReviewCoverage = Field(default_factory=ReviewCoverage)
