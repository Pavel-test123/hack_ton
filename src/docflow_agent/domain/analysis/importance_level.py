"""Три группы важности документа."""

from enum import StrEnum


class ImportanceLevel(StrEnum):
    """Уровень важности документа для внутреннего документооборота."""

    CRITICAL = "critical"
    IMPORTANT = "important"
    INFORMATIONAL = "informational"

    @property
    def title_ru(self) -> str:
        """Человекочитаемое название уровня."""
        titles: dict[str, str] = {
            self.CRITICAL: "Критически важный",
            self.IMPORTANT: "Важный",
            self.INFORMATIONAL: "Информационный",
        }
        return titles[self.value]
