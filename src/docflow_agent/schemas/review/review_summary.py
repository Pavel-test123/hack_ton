"""Структурированная сводка по документу в шаблоне модуля парсера."""

from pydantic import BaseModel, Field

from .review_summary_section import ReviewSummarySection


class ReviewSummary(BaseModel):
    """Краткая и подробная сводка с фиксированными разделами."""

    short_summary: str = ""
    detailed_summary: str = ""
    sections: list[ReviewSummarySection] = Field(default_factory=list)
    method: str = "heuristic"
