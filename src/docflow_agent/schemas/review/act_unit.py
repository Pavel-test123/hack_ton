"""Структурная единица акта с привязкой к странице и тексту."""

from pydantic import BaseModel, Field

from .act_unit_kind import ActUnitKind


class ActUnit(BaseModel):
    """Фрагмент документа, к которому можно привязать цитату и находку."""

    id: str = Field(min_length=1)
    kind: ActUnitKind = ActUnitKind.OTHER
    number: str | None = None
    text: str = ""
    page_from: int = Field(default=1, ge=1)
    page_to: int | None = Field(default=None, ge=1)
    parent_id: str | None = None
    path: str = ""
    children_ids: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    bbox: tuple[float, float, float, float] | None = None
