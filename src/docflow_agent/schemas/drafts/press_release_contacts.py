"""Контакты пресс-службы в пресс-релизе."""

from pydantic import BaseModel, ConfigDict, Field


class PressReleaseContacts(BaseModel):
    """Контактные данные для публикации."""

    model_config = ConfigDict(extra="ignore")

    department: str | None = Field(default=None, max_length=512)
    name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=64)
    email: str | None = Field(default=None, max_length=255)
