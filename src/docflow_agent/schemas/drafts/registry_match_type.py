"""Способ, которым акт найден в реестре."""

from enum import StrEnum


class RegistryMatchType(StrEnum):
    """Точное совпадение, номер, заголовок или смысловой поиск."""

    REGISTRY = "registry"
    NUMBER = "number"
    TITLE = "title"
    SEMANTIC = "semantic"
