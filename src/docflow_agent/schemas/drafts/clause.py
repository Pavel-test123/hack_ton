"""Пункт постановляющей части."""

from pydantic import BaseModel, Field

from .subclause import Subclause


class Clause(BaseModel):
    """Пункт акта с исполнителем, сроком и подпунктами."""

    id: str = ""
    number: int | str = 0
    kind: str = "other"
    section: str = "body"
    text: str | None = None
    executor: str | None = None
    deadline: str | None = None
    attachment_ids: list[str] = Field(default_factory=list)
    subclauses: list[Subclause] = Field(default_factory=list)
