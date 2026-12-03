"""Событие прогресса проверки для WebSocket."""

from pydantic import BaseModel, Field

from .review_report import ReviewReport


class ReviewProgressEvent(BaseModel):
    """Этап проверки, процент и опциональный финальный отчёт."""

    stage: str
    percent: int = Field(default=0, ge=0, le=100)
    message: str = ""
    report: ReviewReport | None = None
    error: str | None = None
