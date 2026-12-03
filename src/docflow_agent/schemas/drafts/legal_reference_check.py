"""Результат проверки одной правовой ссылки."""

from pydantic import BaseModel, Field

from .legal_reference import LegalReference
from .legal_reference_status import LegalReferenceStatus
from .registry_act import RegistryAct


class LegalReferenceCheck(BaseModel):
    """Ссылка, её статус и найденные акты."""

    reference: LegalReference
    status: LegalReferenceStatus
    matched_act: RegistryAct | None = None
    similar_acts: list[RegistryAct] = Field(default_factory=list)
    note: str | None = None
