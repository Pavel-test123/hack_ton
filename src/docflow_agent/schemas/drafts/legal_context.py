"""Контекст проверки правовых оснований."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from .legal_reference_check import LegalReferenceCheck
from .registry_act import RegistryAct


class LegalContext(BaseModel):
    """Что найдено в реестре до генерации проекта."""

    checked_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    references: list[LegalReferenceCheck] = Field(default_factory=list)
    similar_acts: list[RegistryAct] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
