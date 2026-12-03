"""LLM-судья для внешних конфликтов."""

from ...schemas.review.external_conflict_candidate import ExternalConflictCandidate
from ...schemas.review.external_conflict_verdict import ExternalConflictVerdict
from .client import LLMClient
from .prompts.external_conflict import (
    EXTERNAL_CONFLICT_SYSTEM_PROMPT,
    build_external_conflict_prompt,
)


class LLMExternalConflictJudge:
    """Просит LLM сравнить утверждение проекта с внешней нормой."""

    def __init__(self, client: LLMClient) -> None:
        self._client = client

    async def judge(
        self,
        candidate: ExternalConflictCandidate,
    ) -> ExternalConflictVerdict:
        raw = await self._client.complete_json(
            system_prompt=EXTERNAL_CONFLICT_SYSTEM_PROMPT,
            user_prompt=build_external_conflict_prompt(candidate),
        )
        return ExternalConflictVerdict.model_validate(raw)
