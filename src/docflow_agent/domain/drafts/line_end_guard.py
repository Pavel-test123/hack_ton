"""Защита строк от переноса на служебном слове или тире."""

import re
from collections.abc import Iterable

NO_BREAK_SPACE = "\u00a0"

_PREPOSITIONS: tuple[str, ...] = (
    "без",
    "близ",
    "благодаря",
    "в",
    "ввиду",
    "вдоль",
    "вместо",
    "вне",
    "внутри",
    "во",
    "вокруг",
    "вопреки",
    "возле",
    "вследствие",
    "для",
    "до",
    "за",
    "из",
    "к",
    "ко",
    "кроме",
    "между",
    "мимо",
    "на",
    "над",
    "навстречу",
    "наперекор",
    "о",
    "об",
    "около",
    "от",
    "перед",
    "по",
    "под",
    "помимо",
    "поперёк",
    "после",
    "посреди",
    "при",
    "про",
    "ради",
    "с",
    "сверх",
    "сквозь",
    "со",
    "среди",
    "у",
    "через",
)
_CONJUNCTIONS: tuple[str, ...] = (
    "а",
    "да",
    "если",
    "же",
    "зато",
    "и",
    "или",
    "как",
    "когда",
    "либо",
    "нежели",
    "но",
    "однако",
    "пока",
    "поскольку",
    "потому",
    "поэтому",
    "притом",
    "причём",
    "так",
    "также",
    "тогда",
    "тоже",
    "хотя",
    "чем",
    "что",
    "чтобы",
)
_PARTICLES: tuple[str, ...] = (
    "бы",
    "ведь",
    "вот",
    "даже",
    "именно",
    "ли",
    "лишь",
    "не",
    "ни",
    "только",
    "уж",
)
_FUNCTION_WORDS: tuple[str, ...] = tuple(
    dict.fromkeys((*_PREPOSITIONS, *_CONJUNCTIONS, *_PARTICLES))
)
_FUNCTION_WORD_SET = frozenset(_FUNCTION_WORDS)
_FUNCTION_WORD_RE = re.compile(
    r"(?<![А-Яа-яЁёA-Za-z])"
    r"(?P<word>"
    + "|".join(sorted(_FUNCTION_WORDS, key=len, reverse=True))
    + r")[ \t]+",
    re.IGNORECASE,
)
_DASH_RE = re.compile(r"(?P<dash>[—–])[ \t]+")
_TRAILING_DASH_RE = re.compile(r"[ \t]*[—–][ \t]*$")
_TRAILING_PUNCT_RE = re.compile(r"[\s.,;:!?»\"')\]]+$")
_LAST_WORD_RE = re.compile(r"[А-Яа-яЁёA-Za-z]+(?:-[А-Яа-яЁёA-Za-z]+)*")
_INITIALS_RE = re.compile(r"(?:[А-ЯЁA-Z]\.\s*){1,3}$")


class LineEndGuard:
    """Не даёт строке закончиться предлогом, союзом, частицей или тире."""

    def protect(self, text: str) -> str:
        """Заменяет пробелы после служебных слов и тире на неразрывные."""
        if not text:
            return text

        without_trailing_dash = _TRAILING_DASH_RE.sub("", text)
        protected = _FUNCTION_WORD_RE.sub(
            lambda match: f"{match.group('word')}{NO_BREAK_SPACE}",
            without_trailing_dash,
        )
        return _DASH_RE.sub(
            lambda match: f"{match.group('dash')}{NO_BREAK_SPACE}",
            protected,
        )

    def has_forbidden_ending(self, text: str) -> bool:
        """Проверяет, заканчивается ли строка служебным словом или тире."""
        stripped = text.strip()
        if not stripped:
            return False
        if _INITIALS_RE.search(stripped):
            return False
        cleaned = _TRAILING_PUNCT_RE.sub("", stripped)
        if cleaned.endswith(("—", "–")):
            return True
        words = _LAST_WORD_RE.findall(cleaned)
        return bool(words and words[-1].casefold() in _FUNCTION_WORD_SET)

    def forbidden_lines(self, lines: Iterable[str]) -> list[str]:
        """Возвращает строки, заканчивающиеся служебным словом или тире."""
        return [line for line in lines if self.has_forbidden_ending(line)]
