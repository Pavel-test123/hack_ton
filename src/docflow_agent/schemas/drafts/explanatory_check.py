"""Пункт чек-листа пояснительной записки."""

from pydantic import BaseModel, Field


class ExplanatoryCheck(BaseModel):
    """Один пункт проверки пояснительной записки."""

    status: str = "unknown"
    text: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
