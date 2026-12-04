"""Документ каталога проверенных правовых оснований."""

from pydantic import BaseModel, Field

from .legal_basis_catalog_entry import LegalBasisCatalogEntry


class LegalBasisCatalogDocument(BaseModel):
    """Версия каталога и список актов."""

    version: str = "v1"
    acts: list[LegalBasisCatalogEntry] = Field(default_factory=list)
