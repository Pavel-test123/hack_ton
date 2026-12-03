"""Схема JSON-ответа LLM по анализу документа."""

from typing import Any

from pydantic import BaseModel, Field, field_validator

from ...domain.analysis.importance_dimensions import ImportanceDimensions
from ...domain.analysis.importance_type import ImportanceType


class LLMAnalysisPayload(BaseModel):
    """Ожидаемый ответ модели: оценки по критериям и сводки."""

    dimensions: ImportanceDimensions
    importance_type: ImportanceType = ImportanceType.OTHER
    importance_reason: str = Field(default="", max_length=2000)
    critical_evidence: list[str] = Field(default_factory=list, max_length=20)
    short_summary: str = Field(min_length=1, max_length=600)
    detailed_summary: str = Field(min_length=1, max_length=8000)
    summary: str | None = Field(default=None, max_length=8000)

    @field_validator("importance_type", mode="before")
    @classmethod
    def normalize_importance_type(cls, value: Any) -> Any:
        """Приводит русские названия типа к enum."""
        if not isinstance(value, str):
            return value
        mapping = {
            "стратегический": ImportanceType.STRATEGIC,
            "нормативный": ImportanceType.NORMATIVE,
            "финансовый": ImportanceType.FINANCIAL,
            "социальный": ImportanceType.SOCIAL,
            "организационный": ImportanceType.ORGANIZATIONAL,
            "кадровый": ImportanceType.PERSONNEL,
            "операционный": ImportanceType.OPERATIONAL,
            "информационный": ImportanceType.INFORMATIONAL,
            "технический": ImportanceType.TECHNICAL,
            "иной": ImportanceType.OTHER,
        }
        return mapping.get(value.strip().lower(), value)
