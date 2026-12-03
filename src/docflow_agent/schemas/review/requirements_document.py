"""Каталог требований из requirements.json."""

from pydantic import BaseModel, ConfigDict, Field

from .requirement import Requirement


class RequirementsDocument(BaseModel):
    """Версионируемый набор требований и границы его применения."""

    model_config = ConfigDict(extra="ignore")

    version: str = "0.1.0"
    checked_on: str | None = None
    scope: str | None = None
    requirements: list[Requirement] = Field(default_factory=list)
