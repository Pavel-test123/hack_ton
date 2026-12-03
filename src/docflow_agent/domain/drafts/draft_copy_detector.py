"""Проверка, не скопирован ли текст акта дословно."""

import re

from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.legal_context import LegalContext
from ...schemas.drafts.review_flag import ReviewFlag

_TOKEN_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)
_SHINGLE_SIZE = 8
_MIN_SHINGLES = 3
_COPY_THRESHOLD = 0.6


class DraftCopyDetector:
    """Ищет длинные совпадающие фрагменты с найденными актами."""

    def check(
        self,
        document: DraftDocument,
        context: LegalContext,
    ) -> list[ReviewFlag]:
        sources = [
            act
            for act in self._acts(context)
            if act.excerpt
        ]
        if not sources:
            return []

        flags: list[ReviewFlag] = []
        for clause in document.clauses:
            text = clause.text or ""
            clause_shingles = self._shingles(text)
            if len(clause_shingles) < _MIN_SHINGLES:
                continue
            for act in sources:
                source_shingles = self._shingles(act.excerpt or "")
                if len(source_shingles) < _MIN_SHINGLES:
                    continue
                overlap = len(clause_shingles & source_shingles)
                score = overlap / len(clause_shingles)
                if score < _COPY_THRESHOLD:
                    continue
                flags.append(
                    ReviewFlag(
                        code="TEXT_MAY_BE_COPIED",
                        message=(
                            f"Пункт {clause.number} близок к тексту акта "
                            f"«{act.title}». Переформулируйте своими словами."
                        ),
                    )
                )
                break
        return flags

    def _acts(self, context: LegalContext) -> list:
        acts = []
        for check in context.references:
            if check.matched_act is not None:
                acts.append(check.matched_act)
            acts.extend(check.similar_acts)
        acts.extend(context.similar_acts)
        return list({act.id: act for act in acts}.values())

    def _shingles(self, text: str) -> set[tuple[str, ...]]:
        tokens = _TOKEN_RE.findall(text.casefold())
        if len(tokens) < _SHINGLE_SIZE:
            return set()
        return {
            tuple(tokens[index : index + _SHINGLE_SIZE])
            for index in range(len(tokens) - _SHINGLE_SIZE + 1)
        }
