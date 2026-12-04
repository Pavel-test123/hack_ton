"""Улучшение описания проекта акта через LLM."""

from ...core.config import Settings
from ...core.exceptions.draft_generation_error import DraftGenerationError
from ...infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ...infrastructure.llm.client import LLMClient
from ...infrastructure.llm.prompts.draft_prompt_improvement import (
    DRAFT_PROMPT_IMPROVE_SYSTEM_PROMPT,
    build_draft_prompt_improve_prompt,
)
from ...schemas.drafts.draft_prompt_improve_request import (
    DraftPromptImproveRequest,
)
from ...schemas.drafts.draft_prompt_improve_response import (
    DraftPromptImproveResponse,
)


class ImproveDraftPromptUseCase:
    """Переписывает описание пользователя в полное техническое задание."""

    def __init__(
        self,
        client: LLMClient,
        catalog: DraftTemplateCatalog,
        settings: Settings,
    ) -> None:
        self._client = client
        self._catalog = catalog
        self._settings = settings

    async def execute(
        self,
        request: DraftPromptImproveRequest,
    ) -> DraftPromptImproveResponse:
        if not self._settings.llm_enabled or not self._settings.llm_api_key:
            raise DraftGenerationError(
                "LLM не настроена: включите LLM_ENABLED и заполните LLM_API_KEY"
            )
        profile = self._catalog.get_profile(request.document_type)
        raw = await self._client.complete_json(
            system_prompt=DRAFT_PROMPT_IMPROVE_SYSTEM_PROMPT,
            user_prompt=build_draft_prompt_improve_prompt(request, profile),
        )
        prompt = raw.get("prompt")
        if not isinstance(prompt, str) or len(prompt.strip()) < 10:
            raise DraftGenerationError("LLM вернула пустое описание")
        return DraftPromptImproveResponse(prompt=prompt.strip()[:20000])
