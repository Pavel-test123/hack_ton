"""Изменение существующего акта."""

from pydantic import BaseModel


class Amendment(BaseModel):
    """Описание операции по изменению акта."""

    act: str | None = None
    revision: str | None = None
    unit: str | None = None
    operation: str | None = None
    new_text: str | None = None
