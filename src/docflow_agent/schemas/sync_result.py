"""Результат синхронизации."""

from pydantic import BaseModel, Field


class SyncResult(BaseModel):
    started_at: str
    finished_at: str | None = None
    scanned: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
    failed: int = 0
    errors: list[str] = Field(default_factory=list)
