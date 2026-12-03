"""Результат анализа документа."""

from pydantic import BaseModel, Field

from .importance_level import ImportanceLevel
from .importance_type import ImportanceType


class DocumentAnalysis(BaseModel):
    """Итог анализа одного документа."""

    importance: ImportanceLevel
    importance_score: int = Field(ge=0, le=100)
    importance_type: ImportanceType = ImportanceType.OTHER
    importance_reason: str = ""
    summary: str
    short_summary: str = ""
    detailed_summary: str = ""
    method: str
