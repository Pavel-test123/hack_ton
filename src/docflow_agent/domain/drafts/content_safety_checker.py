"""Проверка пользовательских формулировок на недопустимый контент."""

from ...schemas.drafts.draft_create_request import DraftCreateRequest

_PROFANITY = (
    "пизд",
    "хуй",
    "хуё",
    "хуе",
    "бляд",
    "ебан",
    "ебат",
    "ебуч",
    "мудак",
    "залуп",
    "гандон",
    "долбоёб",
    "нахуй",
)

_VIOLENCE = (
    "сажать на бутылку",
    "обсывать",
    "избивать",
    "избить",
    "убивать",
    "убить",
    "пытать",
    "пытки",
    "расстрелять",
    "казнить",
    "насиловать",
    "грабить",
    "поджигать",
    "взорвать",
)


class ContentSafetyChecker:
    """Ищет ругань и призывы к противоправным действиям."""

    def check_text(self, value: str | None) -> list[str]:
        if not value:
            return []
        lowered = value.casefold().replace("ё", "е")
        issues: list[str] = []
        if any(word in lowered for word in _PROFANITY):
            issues.append("нецензурная лексика")
        if any(phrase in lowered for phrase in _VIOLENCE):
            issues.append("описание противоправных или насильственных действий")
        return issues

    def check_request(self, request: DraftCreateRequest) -> list[str]:
        fields = {
            "преамбула": request.preamble,
            "суть": request.body,
            "заключение": request.conclusion,
            "предмет": request.prompt,
        }
        issues: list[str] = []
        for name, value in fields.items():
            found = self.check_text(value)
            if found:
                issues.append(f"{name}: {', '.join(found)}")
        return issues

    def check_values(self, values: list[str]) -> list[str]:
        issues: list[str] = []
        for value in values:
            found = self.check_text(value)
            if found:
                issues.append(", ".join(found))
        return list(dict.fromkeys(issues))
