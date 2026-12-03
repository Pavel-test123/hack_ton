"""Результат поиска нормы под утверждение."""

from pydantic import BaseModel, Field

from .norm_record import NormRecord


class NormMatch(BaseModel):
    """Найденная норма и степень её лексической близости."""

    norm: NormRecord
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    matched_terms: list[str] = Field(default_factory=list)
