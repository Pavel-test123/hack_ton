"""Нормативное утверждение, извлечённое из акта."""

from pydantic import BaseModel, Field

from .claim_modality import ClaimModality


class Claim(BaseModel):
    """Одно утверждение с ролями, условиями и привязкой к цитате."""

    id: str = Field(min_length=1)
    unit_id: str | None = None
    path: str | None = None
    page_from: int = Field(default=1, ge=1)
    page_to: int | None = Field(default=None, ge=1)
    quote: str = Field(min_length=1)
    actor: str | None = None
    action: str | None = None
    object: str | None = None
    condition: str | None = None
    deadline: str | None = None
    modality: ClaimModality = ClaimModality.OTHER
    scope: str | None = None
    value: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
