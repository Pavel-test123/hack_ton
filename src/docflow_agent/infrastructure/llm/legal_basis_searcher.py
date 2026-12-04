"""ИИ-контур подбора правовых оснований для проекта акта."""

import re

from pydantic import ValidationError

from ...core.config import Settings
from ...core.exceptions.llm_error import LLMError
from ...core.logger import get_logger
from ...schemas.drafts.legal_basis_candidate import LegalBasisCandidate
from ...schemas.drafts.legal_basis_candidate_list import LegalBasisCandidateList
from ...schemas.drafts.registry_act import RegistryAct
from .client import LLMClient
from .prompts.legal_basis_search import (
    LEGAL_BASIS_SEARCH_SYSTEM_PROMPT,
    build_legal_basis_search_prompt,
)

logger = get_logger(__name__)

_NON_WORD_RE = re.compile(r"[^а-яёa-z0-9]+", re.IGNORECASE)


class LLMLegalBasisSearcher:
    """Просит LLM предложить правовые основания для проекта."""

    def __init__(self, client: LLMClient, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def search(
        self,
        *,
        text: str,
        known_acts: list[RegistryAct] | None = None,
        limit: int = 6,
    ) -> list[LegalBasisCandidate]:
        if not self._settings.llm_enabled or not self._settings.llm_api_key:
            return []
        try:
            raw = await self._client.complete_json(
                system_prompt=LEGAL_BASIS_SEARCH_SYSTEM_PROMPT,
                user_prompt=build_legal_basis_search_prompt(
                    text=text,
                    known_acts=known_acts,
                ),
            )
            parsed = LegalBasisCandidateList.model_validate(raw)
        except (LLMError, ValidationError) as exc:
            logger.warning(
                "ИИ-поиск правовых оснований не удался, использую fallback: %s",
                exc,
            )
            return []

        candidates: list[LegalBasisCandidate] = []
        seen: set[str] = set()
        for candidate in parsed.candidates:
            if not candidate.is_usable():
                continue
            key = self._key(candidate)
            if key in seen:
                continue
            seen.add(key)
            candidates.append(candidate)
        return candidates[:limit]

    def _key(self, candidate: LegalBasisCandidate) -> str:
        if candidate.number:
            number = _NON_WORD_RE.sub("", candidate.number.casefold())
            return f"number:{number}"
        title = _NON_WORD_RE.sub(" ", (candidate.title or "").casefold())
        return f"title:{' '.join(title.split())[:120]}"
