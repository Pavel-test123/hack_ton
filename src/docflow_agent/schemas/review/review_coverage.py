"""Границы проверки: что именно и по какому корпусу проверяли."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class ReviewCoverage(BaseModel):
    """Честное описание покрытия вместо обещания проверить всё право."""

    checks: list[str] = Field(default_factory=list)
    external_checked: bool = False
    corpus_version: str | None = None
    corpus_acts: int = Field(default=0, ge=0)
    checked_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    limitations: list[str] = Field(default_factory=list)
