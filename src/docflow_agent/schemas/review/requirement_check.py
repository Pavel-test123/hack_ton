"""Результат проверки одного требования."""

from pydantic import BaseModel, Field

from .requirement_status import RequirementStatus


class RequirementCheck(BaseModel):
    """Статус требования и связанные с ним находки."""

    requirement_id: str
    status: RequirementStatus = RequirementStatus.UNKNOWN
    message: str = ""
    finding_ids: list[str] = Field(default_factory=list)
