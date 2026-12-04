"""Представление пресс-релиза для API."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from .press_release import PressRelease
from .press_release_tone import PressReleaseTone


class PressReleaseRead(BaseModel):
    """Сохранённый релиз и признак устаревания."""

    id: UUID
    draft_id: UUID
    tone: PressReleaseTone
    payload: PressRelease
    source_draft_version: int
    is_stale: bool
    created_at: datetime
    updated_at: datetime
