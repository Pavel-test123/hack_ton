"""Описание профиля правового акта."""

from pydantic import BaseModel, Field

from .draft_type import DraftType


class DraftProfile(BaseModel):
    """Профиль шаблона: кто издаёт акт и как он называется."""

    document_type: DraftType
    label: str
    issuer: str
    printed_kind: str
    operative_formula: str | None = None
    number_suffix: str
    required_fields: list[str] = Field(default_factory=list)
