"""Модели PostgreSQL."""

from .document import Document
from .draft import Draft
from .press_release import DraftPressRelease
from .review import Review

__all__ = ["Document", "Draft", "DraftPressRelease", "Review"]
