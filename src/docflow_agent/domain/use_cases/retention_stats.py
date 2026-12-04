"""Статистика очистки устаревших данных."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class RetentionStats(BaseModel):
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None
    reviews_deleted: int = 0
    drafts_deleted: int = 0
    files_deleted: int = 0
