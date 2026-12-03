"""Результат проверки кандидата судьёй."""

from pydantic import BaseModel, Field

from .contradiction_type import ContradictionType
from .contradiction_verdict_status import ContradictionVerdictStatus
from .finding_severity import FindingSeverity


class ContradictionVerdict(BaseModel):
    """Обоснованный вердикт по паре утверждений."""

    status: ContradictionVerdictStatus = ContradictionVerdictStatus.UNKNOWN
    contradiction_type: ContradictionType | None = None
    severity: FindingSeverity = FindingSeverity.MAJOR
    explanation: str = ""
    recommendation: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
