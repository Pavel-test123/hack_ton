"""Норма внешнего акта для смысловой сверки."""

from datetime import date as date_type

from pydantic import BaseModel, Field

from .act_status import ActStatus


class NormRecord(BaseModel):
    """Фрагмент внешнего акта с привязкой к статье и редакции."""

    id: str = Field(min_length=1)
    act_type: str
    act_number: str
    act_date: date_type
    act_title: str
    article: str
    text: str = Field(min_length=1)
    status: ActStatus = ActStatus.ACTIVE
    edition: str | None = None
    source_url: str | None = None
    keywords: list[str] = Field(default_factory=list)
