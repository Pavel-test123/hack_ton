"""Результат определения типа акта."""

from pydantic import BaseModel, Field

from ..drafts.draft_type import DraftType
from .type_candidate import TypeCandidate
from .type_detection_status import TypeDetectionStatus


class TypeDetection(BaseModel):
    """Тип, уверенность, признаки и конфликтующие сигналы."""

    status: TypeDetectionStatus = TypeDetectionStatus.UNKNOWN
    document_type: DraftType | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence: list[str] = Field(default_factory=list)
    candidates: list[TypeCandidate] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
