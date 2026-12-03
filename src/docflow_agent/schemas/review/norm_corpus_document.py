"""Корпус внешних норм для смысловой сверки."""

from pydantic import BaseModel, Field

from .norm_record import NormRecord


class NormCorpusDocument(BaseModel):
    """Версия, ограничения и состав корпуса норм."""

    version: str = "v0"
    checked_on: str | None = None
    limitations: list[str] = Field(default_factory=list)
    norms: list[NormRecord] = Field(default_factory=list)
