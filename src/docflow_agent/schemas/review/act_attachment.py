"""Приложение к акту и ссылки на него из основного текста."""

from pydantic import BaseModel, Field


class ActAttachment(BaseModel):
    """Приложение или утверждаемый документ в составе PDF."""

    id: str = Field(min_length=1)
    kind: str | None = None
    title: str | None = None
    page_from: int = Field(default=1, ge=1)
    page_to: int | None = Field(default=None, ge=1)
    referenced_by_unit_ids: list[str] = Field(default_factory=list)
