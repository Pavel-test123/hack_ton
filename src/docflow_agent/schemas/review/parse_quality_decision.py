"""Решение parse quality gate."""

from pydantic import BaseModel, Field

from .parse_quality_mode import ParseQualityMode


class ParseQualityDecision(BaseModel):
    """Можно ли запускать проверки и в каком режиме."""

    allowed: bool = True
    mode: ParseQualityMode = ParseQualityMode.FULL
    reasons: list[str] = Field(default_factory=list)
