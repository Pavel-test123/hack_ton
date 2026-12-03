"""Приложение к акту."""

from pydantic import BaseModel


class Attachment(BaseModel):
    """Приложение или утверждаемый документ."""

    id: str = ""
    title: str | None = None
    text: str | None = None
    mark: str | None = None
