"""Статистика пакетного анализа документов."""

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class AnalysisStats(BaseModel):
    """Счётчики обработки документов в пакетном режиме."""

    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None
    processed: int = 0
    analyzed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: list[str] = Field(default_factory=list)

    def fail(self, message: str) -> None:
        self.failed += 1
        if len(self.errors) < 20:
            self.errors.append(message)

    def as_dict(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "processed": self.processed,
            "analyzed": self.analyzed,
            "failed": self.failed,
            "skipped": self.skipped,
            "errors": self.errors,
        }
