"""Сводный отчёт по требованиям."""

from pydantic import BaseModel, Field

from .requirement_check import RequirementCheck


class RequirementsReport(BaseModel):
    """Проверка всех требований каталога с подсчётом статусов."""

    catalog_version: str = "0.1.0"
    total: int = 0
    passed: int = 0
    failed: int = 0
    manual: int = 0
    not_applicable: int = 0
    unknown: int = 0
    checks: list[RequirementCheck] = Field(default_factory=list)
