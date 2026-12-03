"""Лексический retrieval внешних норм под утверждение проекта."""

import re

from ...schemas.review.claim import Claim
from ...schemas.review.norm_match import NormMatch
from ...schemas.review.norm_record import NormRecord

_TOKEN_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)
_SUFFIXES: tuple[str, ...] = (
    "ения",
    "ению",
    "ение",
    "ении",
    "ого",
    "его",
    "ому",
    "ему",
    "ыми",
    "ими",
    "ами",
    "ями",
    "ах",
    "ях",
    "ов",
    "ев",
    "ей",
    "ии",
    "ия",
    "ию",
    "ем",
    "ом",
    "ая",
    "ое",
    "ые",
    "ий",
    "ый",
    "ой",
    "ам",
    "ям",
    "а",
    "я",
    "ы",
    "и",
    "у",
    "ю",
    "е",
    "о",
)
_STOPWORDS: set[str] = {
    "и",
    "в",
    "во",
    "на",
    "с",
    "со",
    "по",
    "для",
    "не",
    "что",
    "как",
    "из",
    "от",
    "до",
    "или",
    "при",
    "это",
    "его",
    "ее",
    "их",
    "к",
    "ко",
    "о",
    "об",
    "the",
    "and",
}


class NormRetriever:
    """Ранжирует нормы по пересечению терминов с утверждением."""

    def retrieve(
        self,
        claim: Claim,
        norms: list[NormRecord],
        *,
        top_k: int = 3,
    ) -> list[NormMatch]:
        claim_tokens = self._tokens(self._claim_text(claim))
        matches: list[NormMatch] = []
        for norm in norms:
            norm_tokens = self._tokens(
                " ".join([norm.text, *norm.keywords])
            )
            if not claim_tokens or not norm_tokens:
                continue
            intersection = claim_tokens & norm_tokens
            if not intersection:
                continue
            overlap = len(intersection) / len(claim_tokens)
            keyword_tokens = self._tokens(" ".join(norm.keywords))
            keyword_hits = (
                len(intersection & keyword_tokens) / len(keyword_tokens)
                if keyword_tokens
                else 0.0
            )
            score = round(min(1.0, 0.8 * overlap + 0.2 * keyword_hits), 4)
            if score < 0.1:
                continue
            matches.append(
                NormMatch(
                    norm=norm,
                    score=score,
                    matched_terms=sorted(intersection),
                )
            )
        matches.sort(key=lambda item: item.score, reverse=True)
        return matches[:top_k]

    def _claim_text(self, claim: Claim) -> str:
        parts = [
            claim.quote,
            claim.actor,
            claim.action,
            claim.object,
            claim.condition,
            claim.scope,
            claim.value,
            claim.deadline,
        ]
        return " ".join(part for part in parts if part)

    def _tokens(self, text: str) -> set[str]:
        return {
            self._stem(token)
            for token in _TOKEN_RE.findall(text.casefold())
            if len(token) >= 3 and token not in _STOPWORDS
        }

    def _stem(self, token: str) -> str:
        if len(token) <= 5:
            return token
        for suffix in _SUFFIXES:
            if token.endswith(suffix):
                return token[: -len(suffix)]
        return token
