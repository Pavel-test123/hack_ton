"""Факт с источником."""

from pydantic import BaseModel


class SourceFact(BaseModel):
    """Существенный факт и ссылка на подтверждающий источник."""

    id: str = ""
    statement: str | None = None
    document: str | None = None
    page: str | None = None
    verification: str | None = None
