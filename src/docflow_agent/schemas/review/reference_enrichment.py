"""Ответ LLM по одному акту."""

from pydantic import BaseModel, Field

from .act_status import ActStatus
from .reference_source_type import ReferenceSourceType


class ReferenceEnrichment(BaseModel):
    """Статус, актуальность и источник по одному акту."""

    id: str = Field(min_length=1)
    status: ActStatus = ActStatus.UNKNOWN
    actual: bool | None = None
    edition: str | None = None
    source_url: str | None = None
    source_type: ReferenceSourceType = ReferenceSourceType.NONE
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    notes: str | None = None
