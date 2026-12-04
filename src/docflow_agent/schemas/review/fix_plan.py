"""План исправлений по отчёту проверки."""

from uuid import UUID

from pydantic import BaseModel, Field

from .fix_item import FixItem


class FixPlan(BaseModel):
    """Список предложенных правок без автоматического изменения файла."""

    review_id: UUID
    summary: str = ""
    items: list[FixItem] = Field(default_factory=list)
