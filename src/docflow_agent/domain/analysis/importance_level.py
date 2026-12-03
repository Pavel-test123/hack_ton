"""Три группы важности документа."""

from enum import StrEnum


class ImportanceLevel(StrEnum):
    """Уровень важности документа для внутреннего документооборота."""

    CRITICAL = "critical"
    IMPORTANT = "important"
    INFORMATIONAL = "informational"

    @classmethod
    def from_score(cls, score: int) -> "ImportanceLevel":
        if score >= 85:
            return cls.CRITICAL
        if score >= 55:
            return cls.IMPORTANT
        return cls.INFORMATIONAL

    @property
    def title_ru(self) -> str:
        """Человекочитаемое название уровня."""
        titles: dict[str, str] = {
            self.CRITICAL: "Критически важный",
            self.IMPORTANT: "Важный",
            self.INFORMATIONAL: "Информационный",
        }
        return titles[self.value]
