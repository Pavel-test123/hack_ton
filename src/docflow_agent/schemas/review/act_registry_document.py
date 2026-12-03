"""Реестр актов, загруженный из JSON."""

from pydantic import BaseModel, Field

from .act_record import ActRecord


class ActRegistryDocument(BaseModel):
    """Версия и состав проверенного корпуса актов."""

    version: str = "v0"
    checked_on: str | None = None
    acts: list[ActRecord] = Field(default_factory=list)
