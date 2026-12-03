"""Схемы анализа документов."""

from datetime import datetime

from pydantic import BaseModel, Field


class AnalysisResult(BaseModel):
    """Результат пакетного анализа."""

    started_at: datetime
    finished_at: datetime | None = None
    processed: int = 0
    analyzed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: list[str] = Field(default_factory=list)
