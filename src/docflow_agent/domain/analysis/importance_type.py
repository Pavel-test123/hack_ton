"""Тип важности документа."""

from enum import StrEnum


class ImportanceType(StrEnum):
    STRATEGIC = "strategic"
    NORMATIVE = "normative"
    FINANCIAL = "financial"
    SOCIAL = "social"
    ORGANIZATIONAL = "organizational"
    PERSONNEL = "personnel"
    OPERATIONAL = "operational"
    INFORMATIONAL = "informational"
    TECHNICAL = "technical"
    OTHER = "other"

    @property
    def title_ru(self) -> str:
        titles: dict[str, str] = {
            self.STRATEGIC: "Стратегический",
            self.NORMATIVE: "Нормативный",
            self.FINANCIAL: "Финансовый",
            self.SOCIAL: "Социальный",
            self.ORGANIZATIONAL: "Организационный",
            self.PERSONNEL: "Кадровый",
            self.OPERATIONAL: "Операционный",
            self.INFORMATIONAL: "Информационный",
            self.TECHNICAL: "Технический",
            self.OTHER: "Иной",
        }
        return titles[self.value]
