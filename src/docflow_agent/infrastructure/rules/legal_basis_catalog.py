"""Поиск правовых оснований в проверенном каталоге актов."""

import re
from pathlib import Path

from ...schemas.drafts.legal_basis_catalog_document import (
    LegalBasisCatalogDocument,
)
from ...schemas.drafts.legal_basis_catalog_entry import LegalBasisCatalogEntry
from ...schemas.drafts.registry_act import RegistryAct
from ...schemas.drafts.registry_match_type import RegistryMatchType

_NON_WORD_RE = re.compile(r"[^а-яёa-z0-9]+", re.IGNORECASE)
_WORD_RE = re.compile(r"[а-яёa-z]+", re.IGNORECASE)
_NUMBER_SUFFIX_RE = re.compile(r"[а-яёa-z]", re.IGNORECASE)
_GENERIC_TOKENS = frozenset(
    {
        "государствен",
        "государственн",
        "информацион",
        "информационн",
        "систем",
        "обеспечен",
        "развит",
        "утвержден",
        "област",
        "областн",
        "регион",
        "региональн",
        "городск",
        "муниципальн",
        "калининградск",
        "местн",
        "самоуправлен",
        "правов",
        "регулирован",
        "организац",
        "деятельност",
        "общ",
        "порядк",
        "проведен",
        "установлен",
        "определен",
        "предоставлен",
        "распределен",
    }
)
_SUFFIXES = (
    "иями",
    "ями",
    "ами",
    "ией",
    "иях",
    "ях",
    "ах",
    "ого",
    "его",
    "ому",
    "ему",
    "ыми",
    "ими",
    "ых",
    "их",
    "ий",
    "ый",
    "ой",
    "ая",
    "ое",
    "ые",
    "ие",
    "ую",
    "юю",
    "ом",
    "ем",
    "ам",
    "ям",
    "й",
    "ы",
    "и",
    "а",
    "я",
    "у",
    "ю",
    "е",
    "о",
    "ь",
)


class LegalBasisCatalog:
    """Сопоставляет текст запроса с проверенными актами по ключевым словам."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or Path(__file__).parent / "legal_basis_acts.json"
        self._document = LegalBasisCatalogDocument.model_validate_json(
            self._path.read_text(encoding="utf-8")
        )

    def count(self) -> int:
        return len(self._document.acts)

    def search(self, text: str, *, limit: int = 3) -> list[RegistryAct]:
        if not text.strip():
            return []
        normalized = self._normalize(text)
        compact = self._compact(text)
        text_tokens = self._tokens(text)
        scored: list[tuple[float, LegalBasisCatalogEntry]] = []
        for entry in self._document.acts:
            score = self._score(
                entry,
                normalized=normalized,
                compact=compact,
                text_tokens=text_tokens,
            )
            if score >= 3.0:
                scored.append((score, entry))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            self._to_act(entry, score)
            for score, entry in scored[:limit]
        ]

    def find(
        self,
        *,
        number: str | None = None,
        date: str | None = None,
        title: str | None = None,
    ) -> RegistryAct | None:
        number_normalized = (
            self._normalize_number(number) if number else ""
        )
        if number_normalized:
            for entry in self._document.acts:
                if self._normalize_number(entry.number) != number_normalized:
                    continue
                if date and self._normalize_date(entry.date) != self._normalize_date(
                    date
                ):
                    continue
                return self._to_act(entry, 10.0)
        if title:
            title_normalized = self._normalize(title)
            if len(title_normalized) >= 12:
                for entry in self._document.acts:
                    entry_normalized = self._normalize(entry.title)
                    if len(entry_normalized) < 12:
                        continue
                    if (
                        title_normalized in entry_normalized
                        or entry_normalized in title_normalized
                    ):
                        return self._to_act(entry, 6.0)
        return None

    def _score(
        self,
        entry: LegalBasisCatalogEntry,
        *,
        normalized: str,
        compact: str,
        text_tokens: list[str],
    ) -> float:
        score = 0.0
        number = self._normalize_number(entry.number)
        if number:
            if _NUMBER_SUFFIX_RE.search(entry.number):
                if number in compact:
                    score += 10.0
            elif re.search(
                rf"(?:№|постановлени[ея]|приказ[ае]?)\s*{re.escape(number)}\b",
                normalized,
            ):
                score += 10.0
        for keyword in entry.keywords:
            if any(character.isdigit() for character in keyword):
                continue
            keyword_tokens = self._tokens(keyword)
            if self._contains_sequence(text_tokens, keyword_tokens):
                if keyword_tokens and all(
                    token in _GENERIC_TOKENS for token in keyword_tokens
                ):
                    score += 1.0
                else:
                    score += 3.0
        title_tokens = self._tokens(entry.title)[:5]
        if (
            len(title_tokens) >= 3
            and any(token not in _GENERIC_TOKENS for token in title_tokens)
            and self._contains_sequence(text_tokens, title_tokens)
        ):
            score += 6.0
        return score

    def _to_act(self, entry: LegalBasisCatalogEntry, score: float) -> RegistryAct:
        return RegistryAct(
            id=f"catalog:{entry.number}:{entry.date}",
            title=entry.title,
            act_type=entry.act_type,
            number=entry.number,
            date=entry.date,
            issuer=entry.issuer,
            region=entry.region,
            status="active",
            source_url=entry.source_url,
            excerpt=None,
            score=min(1.0, round(score / 10.0, 2)),
            match_type=RegistryMatchType.REGISTRY,
        )

    def _normalize(self, value: str) -> str:
        text = value.casefold().replace("ё", "е")
        return " ".join(_NON_WORD_RE.sub(" ", text).split())

    def _compact(self, value: str) -> str:
        text = value.casefold().replace("ё", "е")
        return re.sub(r"[^а-яёa-z0-9-]+", "", text)

    def _normalize_number(self, value: str) -> str:
        text = value.casefold().replace("ё", "е")
        text = text.replace("–", "-").replace("—", "-")
        return re.sub(r"\s+", "", text)

    def _normalize_date(self, value: str) -> str:
        text = value.strip()
        match = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", text)
        if match:
            day, month, year = match.groups()
            return f"{year}-{month}-{day}"
        return text

    def _tokens(self, value: str) -> list[str]:
        text = value.casefold().replace("ё", "е")
        return [self._stem(word) for word in _WORD_RE.findall(text)]

    def _stem(self, word: str) -> str:
        if len(word) <= 4:
            return word
        for suffix in _SUFFIXES:
            if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                return word[: -len(suffix)]
        return word

    def _contains_sequence(
        self,
        text_tokens: list[str],
        keyword_tokens: list[str],
    ) -> bool:
        if not keyword_tokens:
            return False
        if len(keyword_tokens) == 1:
            return keyword_tokens[0] in text_tokens
        size = len(keyword_tokens)
        for index in range(len(text_tokens) - size + 1):
            if text_tokens[index : index + size] == keyword_tokens:
                return True
        text_set = set(text_tokens)
        return all(token in text_set for token in keyword_tokens)
