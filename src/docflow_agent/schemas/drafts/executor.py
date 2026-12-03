"""Исполнитель проекта."""

from pydantic import BaseModel


class Executor(BaseModel):
    """Контактные данные исполнителя."""

    full_name: str | None = None
    phone: str | None = None
    department: str | None = None
