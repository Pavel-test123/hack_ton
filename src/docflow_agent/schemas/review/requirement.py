"""Одно требование из каталога requirements.json."""

from pydantic import BaseModel


class Requirement(BaseModel):
    """Требование к проекту акта или пакету документов."""

    id: str
    path: str = ""
    level: str = "required"
    when: str = ""
    description: str = ""
    source: str = ""
