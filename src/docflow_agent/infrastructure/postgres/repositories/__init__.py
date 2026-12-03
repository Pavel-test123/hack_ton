"""Репозитории PostgreSQL."""

from .document_repository import DocumentRepository
from .draft_repository import DraftRepository

__all__ = ["DocumentRepository", "DraftRepository"]
