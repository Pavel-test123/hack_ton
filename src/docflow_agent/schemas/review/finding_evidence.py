"""Доказательство, на котором основана находка."""

from pydantic import BaseModel, Field

from .evidence_source import EvidenceSource


class FindingEvidence(BaseModel):
    """Цитата из документа или внешнего акта с привязкой к месту."""

    source: EvidenceSource = EvidenceSource.DOCUMENT
    unit_id: str | None = None
    page_from: int = Field(default=1, ge=1)
    page_to: int | None = Field(default=None, ge=1)
    quote: str = Field(min_length=1)
    path: str | None = None
    act_title: str | None = None
    act_number: str | None = None
    act_date: str | None = None
    act_article: str | None = None
    act_edition: str | None = None
    source_url: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
