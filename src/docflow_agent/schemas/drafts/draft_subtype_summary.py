"""Краткое описание подтипа шаблона проекта акта."""

from pydantic import BaseModel


class DraftSubtypeSummary(BaseModel):
    """Подтип для выбора в интерфейсе и API."""

    id: str
    label: str
    short_label: str | None = None
    priority: str | None = None
    support: str | None = None
