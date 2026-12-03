"""Модальность нормативного утверждения."""

from enum import StrEnum


class ClaimModality(StrEnum):
    """Как именно норма регулирует поведение."""

    OBLIGATION = "obligation"
    PERMISSION = "permission"
    PROHIBITION = "prohibition"
    DEFINITION = "definition"
    OTHER = "other"
