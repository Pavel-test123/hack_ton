"""Способ, которым акт найден в реестре."""

from enum import StrEnum


class RegistryMatchType(StrEnum):
    """Точное совпадение, номер, заголовок, смысловой поиск или ИИ."""

    REGISTRY = "registry"
    NUMBER = "number"
    TITLE = "title"
    SEMANTIC = "semantic"
    AI = "ai"
