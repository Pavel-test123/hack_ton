"""Статус заметки к документу."""

from enum import StrEnum


class DocumentNoteStatus(StrEnum):
    """Заметка открыта или уже обработана."""

    OPEN = "open"
    RESOLVED = "resolved"
