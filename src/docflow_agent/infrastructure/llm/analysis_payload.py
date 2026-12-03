"""Схема JSON-ответа LLM по анализу документа."""

from typing import Any

from pydantic import BaseModel, Field, field_validator

from ...domain.analysis.importance_level import ImportanceLevel
from ...domain.analysis.importance_type import ImportanceType


class LLMAnalysisPayload(BaseModel):
    """Ожидаемый ответ, который модель возвращает в JSON."""

    importance: ImportanceLevel
    importance_score: int = Field(ge=0, le=100)
    importance_type: ImportanceType = ImportanceType.OTHER
    importance_reason: str = Field(default="", max_length=1000)
    short_summary: str = Field(min_length=1, max_length=600)
    detailed_summary: str = Field(min_length=1, max_length=8000)
    summary: str | None = Field(default=None, max_length=8000)

    @field_validator("importance", mode="before")
    @classmethod
    def normalize_importance(cls, value: Any) -> Any:
        """Приводит русские и неточные синонимы уровня к enum."""
        if not isinstance(value, str):
            return value
        mapping = {
            "critical": ImportanceLevel.CRITICAL,
            "high": ImportanceLevel.CRITICAL,
            "критический": ImportanceLevel.CRITICAL,
            "критически важный": ImportanceLevel.CRITICAL,
            "важный": ImportanceLevel.IMPORTANT,
            "important": ImportanceLevel.IMPORTANT,
            "medium": ImportanceLevel.IMPORTANT,
            "средний": ImportanceLevel.IMPORTANT,
            "informational": ImportanceLevel.INFORMATIONAL,
            "low": ImportanceLevel.INFORMATIONAL,
            "info": ImportanceLevel.INFORMATIONAL,
            "информационный": ImportanceLevel.INFORMATIONAL,
            "низкий": ImportanceLevel.INFORMATIONAL,
        }
        return mapping.get(value.strip().lower(), value)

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
