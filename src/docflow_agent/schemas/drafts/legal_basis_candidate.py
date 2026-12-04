"""Кандидат правового основания, предложенный ИИ-контуром."""

from pydantic import BaseModel, Field


class LegalBasisCandidate(BaseModel):
    """Акт, который ИИ считает релевантным проекту."""

    act_type: str | None = None
    number: str | None = None
    date: str | None = None
    title: str | None = None
    issuer: str | None = None
    region: str | None = None
    source_url: str | None = None
    relevance: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    def is_usable(self) -> bool:
        return bool(self.number or self.title) and self.confidence >= 0.4
