"""Вердикт по кандидату на внешний конфликт."""

from pydantic import BaseModel, Field

from .external_conflict_type import ExternalConflictType
from .external_conflict_verdict_status import ExternalConflictVerdictStatus
from .finding_severity import FindingSeverity


class ExternalConflictVerdict(BaseModel):
    """Обоснованный вывод по паре «проект ↔ внешняя норма»."""

    status: ExternalConflictVerdictStatus = ExternalConflictVerdictStatus.UNKNOWN
    conflict_type: ExternalConflictType | None = None
    severity: FindingSeverity = FindingSeverity.MAJOR
    explanation: str = ""
    recommendation: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
