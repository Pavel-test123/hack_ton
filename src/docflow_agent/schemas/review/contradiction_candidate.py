"""Кандидат на противоречие из двух утверждений."""

from pydantic import BaseModel, Field

from .claim import Claim
from .contradiction_type import ContradictionType


class ContradictionCandidate(BaseModel):
    """Пара утверждений, которую стоит проверить судьёй."""

    id: str = Field(min_length=1)
    claim_a: Claim
    claim_b: Claim
    types: list[ContradictionType] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    score: float = Field(default=0.0, ge=0.0, le=1.0)
