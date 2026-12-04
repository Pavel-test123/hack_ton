"""Ответ ИИ-контура по поиску правовых оснований."""

from pydantic import BaseModel, Field

from .legal_basis_candidate import LegalBasisCandidate


class LegalBasisCandidateList(BaseModel):
    """Список предложенных оснований."""

    candidates: list[LegalBasisCandidate] = Field(default_factory=list)
