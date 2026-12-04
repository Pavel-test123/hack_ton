"""Полный шаблон подтипа проекта акта."""

import copy
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .draft_type import DraftType


class DraftSubtypeTemplate(BaseModel):
    """Шаблон подтипа, который передаётся нейросети как контекст."""

    model_config = ConfigDict(extra="ignore")

    id: str
    document_type: DraftType
    label: str
    short_label: str | None = None
    description: str | None = None
    when_to_use: list[str] = Field(default_factory=list)
    not_for: list[str] = Field(default_factory=list)
    priority: str | None = None
    support: str | None = None
    placeholders: list[dict[str, Any]] = Field(default_factory=list)
    generation_rules: list[str] = Field(default_factory=list)
    risk_notes: list[str] = Field(default_factory=list)
    title_template: str | None = None
    preamble_template: str | None = None
    clauses_template: list[dict[str, Any]] = Field(default_factory=list)
    conclusion_template: str | None = None
    attachments_template: list[dict[str, Any]] = Field(default_factory=list)
    llm_template_patch: dict[str, Any] = Field(default_factory=dict)
    request_template: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)

    def merge_into(self, base: dict[str, Any]) -> dict[str, Any]:
        """Накладывает машинный патч подтипа на базовый шаблон профиля."""
        merged = copy.deepcopy(base)
        merged.update(copy.deepcopy(self.llm_template_patch))
        return merged
