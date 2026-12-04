"""Репозитории PostgreSQL."""

from .document_repository import DocumentRepository
from .draft_repository import DraftRepository
from .press_release_repository import PressReleaseRepository

__all__ = [
    "DocumentRepository",
    "DraftRepository",
    "PressReleaseRepository",
]
