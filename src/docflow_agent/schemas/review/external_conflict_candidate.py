"""Кандидат на конфликт с внешней нормой."""

from pydantic import BaseModel, Field

from .claim import Claim
from .norm_record import NormRecord


class ExternalConflictCandidate(BaseModel):
    """Утверждение проекта и норма внешнего акта для проверки судьёй."""

    id: str = Field(min_length=1)
    claim: Claim
    norm: NormRecord
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    matched_terms: list[str] = Field(default_factory=list)
