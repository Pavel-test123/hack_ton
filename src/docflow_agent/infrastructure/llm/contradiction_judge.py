"""LLM-судья для кандидатов на внутреннее противоречие."""

from ...schemas.review.contradiction_candidate import ContradictionCandidate
from ...schemas.review.contradiction_verdict import ContradictionVerdict
from .client import LLMClient
from .prompts.contradiction import (
    CONTRADICTION_SYSTEM_PROMPT,
    build_contradiction_prompt,
)


class LLMContradictionJudge:
    """Просит LLM подтвердить или опровергнуть кандидата."""

    def __init__(self, client: LLMClient) -> None:
        self._client = client

    async def judge(
        self,
        candidate: ContradictionCandidate,
    ) -> ContradictionVerdict:
        raw = await self._client.complete_json(
            system_prompt=CONTRADICTION_SYSTEM_PROMPT,
            user_prompt=build_contradiction_prompt(candidate),
        )
        return ContradictionVerdict.model_validate(raw)
