"""Извлечение ссылок на внешние нормативные акты."""

import re
from datetime import date

from ...schemas.review.act_document import ActDocument
from ...schemas.review.normative_reference import NormativeReference

_REFERENCE_RE = re.compile(
    r"(?P<act_type>федеральн\w*\s+(?:конституционн\w*\s+)?закон\w*|"
    r"закон\w*|указ\w*|постановлени\w*|распоряжени\w*|приказ\w*)"
    r"(?P<body>[^.;]{0,200}?)"
    r"от\s+(?P<date>\d{1,2}\s+[а-яё]+\s+\d{4}(?:\s*(?:года|г\.))?|"
    r"\d{2}\.\d{2}\.\d{4})"
    r"[^.;]{0,100}?"
    r"(?:№|N2|N)\s*(?P<number>\d+(?:[-–—]\w+)?)"
    r"(?P<tail>[^.;]{0,250})",
    re.IGNORECASE,
)
_TITLE_RE = re.compile(r"«([^»]+)»")
_DOTTED_DATE_RE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_RUSSIAN_DATE_RE = re.compile(r"(\d{1,2})\s+([а-яё]+)\s+(\d{4})", re.IGNORECASE)
_MONTHS: dict[str, int] = {
    "января": 1,
    "февраля": 2,
    "марта": 3,
    "апреля": 4,
    "мая": 5,
    "июня": 6,
    "июля": 7,
    "августа": 8,
    "сентября": 9,
    "октября": 10,
    "ноября": 11,
    "декабря": 12,
}


class ReferenceExtractor:
    """Находит полные ссылки вида «акт от даты № номер»."""

    def extract(self, document: ActDocument) -> list[NormativeReference]:
        references: list[NormativeReference] = []
        seen: set[tuple[str | None, str, str | None]] = set()

        for unit in document.units:
            for match in _REFERENCE_RE.finditer(unit.text):
                number = self._normalize_number(match.group("number"))
                date_text = match.group("date").strip()
                key = (unit.id, number, date_text)
                if key in seen:
                    continue
                seen.add(key)
                references.append(
                    NormativeReference(
                        id=f"REF-{len(references) + 1:03d}",
                        act_type=self._normalize_type(match.group("act_type")),
                        number=number,
                        date=self._parse_date(date_text),
                        date_text=date_text,
                        title=self._title(match),
                        issuer=self._issuer(match.group("body")),
                        unit_id=unit.id,
                        path=unit.path or None,
                        page_from=unit.page_from,
                        page_to=unit.page_to,
                        quote=self._quote(unit.text, match.start(), match.end()),
                    )
                )
        return references

    def _normalize_type(self, value: str) -> str:
        text = value.casefold()
        if "федеральн" in text and "закон" in text:
            return "Федеральный закон"
        if "указ" in text:
            return "Указ"
        if "постановлен" in text:
            return "Постановление"
        if "распоряжен" in text:
            return "Распоряжение"
        if "приказ" in text:
            return "Приказ"
        return "Закон"

    def _normalize_number(self, value: str) -> str:
        return value.replace("–", "-").replace("—", "-").upper()

    def _title(self, match: re.Match[str]) -> str | None:
        title_match = _TITLE_RE.search(match.group("tail"))
        if title_match is None:
            title_match = _TITLE_RE.search(match.group("body"))
        return title_match.group(1).strip() if title_match else None

    def _issuer(self, body: str) -> str | None:
        text = body.casefold()
        if "правительства российской федерации" in text:
            return "Правительство Российской Федерации"
        if "правительства калининградской области" in text:
            return "Правительство Калининградской области"
        if "губернатора калининградской области" in text:
            return "Губернатор Калининградской области"
        return None

    def _parse_date(self, value: str) -> date | None:
        dotted = _DOTTED_DATE_RE.search(value)
        if dotted:
            return date(
                int(dotted.group(3)),
                int(dotted.group(2)),
                int(dotted.group(1)),
            )
        russian = _RUSSIAN_DATE_RE.search(value)
        if russian:
            month = _MONTHS.get(russian.group(2).casefold())
            if month is None:
                return None
            return date(int(russian.group(3)), month, int(russian.group(1)))
        return None

    def _quote(self, text: str, start: int, end: int) -> str:
        left = max(0, start - 80)
        right = min(len(text), end + 80)
        quote = re.sub(r"\s+", " ", text[left:right]).strip()
        if left > 0:
            quote = f"…{quote}"
        if right < len(text):
            quote = f"{quote}…"
        return quote or text
