"""Запись реестра нормативных актов."""

from datetime import date as date_type

from pydantic import BaseModel

from .act_status import ActStatus


class ActRecord(BaseModel):
    """Акт с реквизитами, статусом и границами действия."""

    act_type: str
    number: str
    date: date_type
    title: str
    issuer: str | None = None
    status: ActStatus = ActStatus.ACTIVE
    edition: str | None = None
    actual_from: date_type | None = None
    actual_to: date_type | None = None
    source_url: str | None = None
    region: str | None = None
    notes: str | None = None
