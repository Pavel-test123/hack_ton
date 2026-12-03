"""Находка проверки: противоречие, ошибка структуры или языка."""

from pydantic import BaseModel, Field

from .finding_evidence import FindingEvidence
from .finding_severity import FindingSeverity
from .finding_status import FindingStatus
from .review_category import ReviewCategory


class ReviewFinding(BaseModel):
    """Одна проверяемая проблема с цитатами и рекомендацией."""

    id: str = Field(min_length=1)
    category: ReviewCategory = ReviewCategory.OTHER
    type: str = Field(default="other", min_length=1)
    severity: FindingSeverity = FindingSeverity.MAJOR
    title: str = Field(min_length=1)
    evidence: list[FindingEvidence] = Field(default_factory=list)
    requirement_id: str | None = None
    explanation: str | None = None
    recommendation: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    status: FindingStatus = FindingStatus.OPEN
    auto_fixable: bool = False
    requires_legal_review: bool = False
