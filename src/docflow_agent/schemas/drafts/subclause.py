"""Подпункт пункта акта."""

from pydantic import BaseModel


class Subclause(BaseModel):
    """Подпункт с номером вида 1.1."""

    id: str = ""
    number: str = ""
    text: str | None = None
