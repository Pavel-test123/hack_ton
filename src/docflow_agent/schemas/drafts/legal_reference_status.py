"""Статус проверки правовой ссылки в реестре."""

from enum import StrEnum


class LegalReferenceStatus(StrEnum):
    """Найден точно, предложен ИИ, найден похожий акт или не найден."""

    FOUND = "found"
    AI_SUGGESTED = "ai_suggested"
    SIMILAR = "similar"
    NOT_FOUND = "not_found"
