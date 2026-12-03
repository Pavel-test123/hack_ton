"""Статус проверки правовой ссылки в реестре."""

from enum import StrEnum


class LegalReferenceStatus(StrEnum):
    """Найден точно, найден похожий акт или ничего не найдено."""

    FOUND = "found"
    SIMILAR = "similar"
    NOT_FOUND = "not_found"
