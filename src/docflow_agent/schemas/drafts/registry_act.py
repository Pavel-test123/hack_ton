"""Акт, найденный в локальном реестре."""

from pydantic import BaseModel

from .registry_match_type import RegistryMatchType


class RegistryAct(BaseModel):
    """Карточка акта из статического реестра или базы документов."""

    id: str
    title: str
    act_type: str | None = None
    number: str | None = None
    date: str | None = None
    issuer: str | None = None
    region: str | None = None
    status: str | None = None
    source_url: str | None = None
    excerpt: str | None = None
    score: float = 0.0
    match_type: RegistryMatchType = RegistryMatchType.SEMANTIC
