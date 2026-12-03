"""Источник доказательства для находки."""

from enum import StrEnum


class EvidenceSource(StrEnum):
    """Откуда взята цитата: из документа, внешнего акта или требования."""

    DOCUMENT = "document"
    EXTERNAL_ACT = "external_act"
    REQUIREMENT = "requirement"
