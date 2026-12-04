"""Описание внешней ссылки для отчёта."""

from datetime import date as date_type

from pydantic import BaseModel, Field

from .act_status import ActStatus
from .local_document_info import LocalDocumentInfo
from .reference_source_type import ReferenceSourceType


class ReferenceInfo(BaseModel):
    """Ссылка на акт, её статус и официальный источник."""

    id: str = Field(min_length=1)
    act_type: str
    number: str | None = None
    date: date_type | None = None
    date_text: str | None = None
    title: str | None = None
    registry_title: str | None = None
    issuer: str | None = None
    found_in_registry: bool = False
    status: ActStatus | None = None
    actual: bool | None = None
    edition: str | None = None
    notes: str | None = None
    official_url: str
    official_url_kind: str = "search"
    source: str = "publication.pravo.gov.ru"
    source_type: ReferenceSourceType = ReferenceSourceType.NONE
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    unit_id: str | None = None
    path: str | None = None
    page_from: int = Field(default=1, ge=1)
    quote: str = Field(min_length=1)
    local_matches: list[LocalDocumentInfo] = Field(default_factory=list)
