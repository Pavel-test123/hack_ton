"""Источник сведений о статусе акта."""

from enum import StrEnum


class ReferenceSourceType(StrEnum):
    """Откуда получены статус и актуальность."""

    OFFICIAL = "official"
    COMMERCIAL = "commercial"
    LLM_INFERENCE = "llm_inference"
    NONE = "none"
