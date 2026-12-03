"""Оценка важности документа."""

from pydantic import BaseModel, Field

from .importance_level import ImportanceLevel
from .importance_type import ImportanceType


class ImportanceAssessment(BaseModel):
    """Оценка важности с обоснованием и типом."""

    level: ImportanceLevel
    score: int = Field(ge=0, le=100)
    importance_type: ImportanceType = ImportanceType.OTHER
    reason: str = ""
