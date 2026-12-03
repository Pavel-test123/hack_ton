"""Замечание к проекту."""

from pydantic import BaseModel


class ReviewFlag(BaseModel):
    """Флаг, который требует проверки человеком."""

    code: str
    message: str
    resolved: bool = False
