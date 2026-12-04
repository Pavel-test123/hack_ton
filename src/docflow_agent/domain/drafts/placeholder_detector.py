"""Распознавание заглушек и бессодержательных значений в полях запроса."""

import re

_WORD_RE = re.compile(r"[а-яёa-z]+", re.IGNORECASE)
_REPEAT_RE = re.compile(r"(.)\1{3,}", re.IGNORECASE)
_DIGITS_RE = re.compile(r"\d")

_PLACEHOLDER_EXACT = frozenset(
    {
        "",
        "-",
        "—",
        "...",
        "0",
        "1",
        "123",
        "1234",
        "n/a",
        "na",
        "todo",
        "тодо",
        "test",
        "тест",
        "asdf",
        "qwerty",
        "хз",
        "хзхз",
        "нет",
        "не знаю",
        "неизвестно",
        "не указано",
        "придумай сам",
        "придумайте сами",
        "сам придумай",
        "сама придумай",
        "любой",
        "любая",
        "любое",
        "любые",
        "заполнить",
        "заполни",
        "позже",
        "потом",
    }
)

_PHRASE_MARKERS = (
    "придумай сам",
    "придумайте сами",
    "сам придумай",
    "сама придумай",
    "не знаю",
    "неизвестно",
    "не указано",
    "заполнить позже",
    "позже заполнить",
    "lorem ipsum",
)

_WORD_MARKERS = re.compile(
    r"\b(тест|test|todo|тодо|хз|asdf|qwerty|na|n/a)\b",
    re.IGNORECASE,
)


class PlaceholderDetector:
    """Отличает реальные значения от заглушек, мусора и «придумай сам»."""

    def is_placeholder(self, value: str | None) -> bool:
        if value is None:
            return True
        normalized = self._normalize(value)
        if not normalized:
            return True
        if normalized in _PLACEHOLDER_EXACT:
            return True
        if any(marker in normalized for marker in _PHRASE_MARKERS):
            return True
        if _WORD_MARKERS.search(normalized):
            return True
        words = _WORD_RE.findall(normalized)
        if not words:
            # Реквизиты акта могут состоять только из цифр: «219», «3593».
            if (
                _DIGITS_RE.search(normalized)
                and len(normalized) >= 3
                and normalized not in _PLACEHOLDER_EXACT
            ):
                return False
            return True
        if len(normalized) <= 2:
            return True
        if _REPEAT_RE.search(normalized):
            return True
        if (
            len(words) <= 3
            and all(len(word) == 1 for word in words)
            and not _DIGITS_RE.search(normalized)
        ):
            return True
        return False

    def is_meaningful_text(
        self,
        value: str | None,
        *,
        min_length: int,
        min_words: int = 1,
    ) -> bool:
        if self.is_placeholder(value):
            return False
        if value is None:
            return False
        normalized = self._normalize(value)
        words = _WORD_RE.findall(normalized)
        if len(normalized) < min_length or len(words) < min_words:
            return False
        if len(words) > 1 and len(set(words)) == 1:
            return False
        return True

    def is_meaningful_title(self, value: str | None) -> bool:
        if not self.is_meaningful_text(value, min_length=5, min_words=2):
            return False
        if value is None:
            return False
        normalized = self._normalize(value)
        return normalized.startswith("о ") or normalized.startswith("об ")

    def is_meaningful_phone(self, value: str | None) -> bool:
        if value is None:
            return False
        normalized = self._normalize(value)
        if normalized in {"", "-", "—", "0", "1", "123", "1234", "нет"}:
            return False
        return len(_DIGITS_RE.findall(value)) >= 4

    def _normalize(self, value: str) -> str:
        lowered = value.casefold().replace("ё", "е")
        return " ".join(lowered.split())
