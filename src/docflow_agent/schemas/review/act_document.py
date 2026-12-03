"""Нормализованный акт, извлечённый из PDF."""

from pydantic import BaseModel, ConfigDict, Field

from ..drafts.draft_type import DraftType
from .act_attachment import ActAttachment
from .act_metadata import ActMetadata
from .act_table import ActTable
from .act_unit import ActUnit
from .parse_quality import ParseQuality


class ActDocument(BaseModel):
    """Единый контракт между парсером PDF и проверками."""

    model_config = ConfigDict(extra="ignore")

    schema_version: str = "0.1.0"
    document_type: DraftType | None = None
    type_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    type_evidence: list[str] = Field(default_factory=list)
    metadata: ActMetadata = Field(default_factory=ActMetadata)
    units: list[ActUnit] = Field(default_factory=list)
    tables: list[ActTable] = Field(default_factory=list)
    attachments: list[ActAttachment] = Field(default_factory=list)
    parse_quality: ParseQuality = Field(default_factory=ParseQuality)
