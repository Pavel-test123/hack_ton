"""Пояснительная записка к проекту."""

from pydantic import BaseModel, Field

from .explanatory_check import ExplanatoryCheck


class ExplanatoryNote(BaseModel):
    """Сопроводительный документ к проекту акта."""

    title: str | None = None
    checks: dict[str, ExplanatoryCheck] = Field(default_factory=dict)
    signer_position: str | None = None
    signer_name: str | None = None
    executor_name: str | None = None
    executor_phone: str | None = None
