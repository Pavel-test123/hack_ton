"""Результат извлечения правовых ссылок."""

from pydantic import BaseModel, Field

from .legal_reference import LegalReference


class LegalReferenceExtraction(BaseModel):
    """Ссылки из запроса и поисковые запросы для реестра."""

    references: list[LegalReference] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
