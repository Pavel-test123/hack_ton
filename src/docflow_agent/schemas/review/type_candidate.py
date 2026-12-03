"""Кандидат на тип акта с набранными признаками."""

from pydantic import BaseModel, Field

from ..drafts.draft_type import DraftType


class TypeCandidate(BaseModel):
    """Один из четырёх профилей и его вес по найденным признакам."""

    document_type: DraftType
    score: int = Field(default=0, ge=0)
    evidence: list[str] = Field(default_factory=list)
