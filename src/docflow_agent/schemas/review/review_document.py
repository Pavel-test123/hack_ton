"""Краткая карточка проверяемого документа для отчёта."""

from pydantic import BaseModel, Field

from ..drafts.draft_type import DraftType
from .act_metadata import ActMetadata
from .parse_quality import ParseQuality


class ReviewDocument(BaseModel):
    """Сводка документа без полного дерева units."""

    document_type: DraftType | None = None
    type_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    type_evidence: list[str] = Field(default_factory=list)
    metadata: ActMetadata = Field(default_factory=ActMetadata)
    parse_quality: ParseQuality = Field(default_factory=ParseQuality)
    units_total: int = Field(default=0, ge=0)
