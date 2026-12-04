"""Нормализация преамбулы проекта акта.

Убирает служебную формулу из текста преамбулы: она добавляется
рендерером отдельно и не должна дублироваться.
"""

import re

_OPERATIVE_TAIL_RE = re.compile(
    r"\s*(?:"
    r"(?:Правительство\s+Калининградской\s+области\s+)?"
    r"(?:"
    r"п\s*о\s*с\s*т\s*а\s*н\s*о\s*в\s*л\s*я\s*(?:е\s*т|ю)"
    r"|устанавливает\s+следующее"
    r")"
    r"|Правительство\s+Калининградской\s+области\s+устанавливает"
    r")\s*:?\s*\.?\s*$",
    re.IGNORECASE,
)
_TRAILING_SEPARATORS_RE = re.compile(r"[\s,;:]+$")


class PreambleNormalizer:
    """Удаляет формулу «постановляет/устанавливает следующее» из preamble."""

    def normalize(self, text: str | None) -> str | None:
        """Возвращает преамбулу без служебной формулы."""
        if text is None:
            return None
        cleaned = text.strip()
        if not cleaned:
            return None

        without_formula, replacements = _OPERATIVE_TAIL_RE.subn("", cleaned)
        if replacements == 0:
            return cleaned

        normalized = _TRAILING_SEPARATORS_RE.sub("", without_formula).strip()
        if not normalized:
            return None
        if normalized[-1] not in ".!?":
            normalized = f"{normalized}."
        return normalized

    def has_operative_formula(self, text: str | None) -> bool:
        """Проверяет, заканчивается ли текст служебной формулой."""
        if text is None:
            return False
        cleaned = text.strip()
        return bool(cleaned and _OPERATIVE_TAIL_RE.search(cleaned))
