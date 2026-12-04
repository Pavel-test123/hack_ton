"""Генерация пресс-релиза по проекту акта через LLM."""

import json
from typing import Any

from pydantic import ValidationError

from ...core.config import Settings
from ...core.exceptions.press_release_generation_error import (
    PressReleaseGenerationError,
)
from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.press_release import PressRelease
from ...schemas.drafts.press_release_tone import PressReleaseTone
from ..llm.client import LLMClient
from ..llm.prompts.press_release import (
    PRESS_RELEASE_SYSTEM_PROMPT,
    build_press_release_prompt,
)


class PressReleaseGenerator:
    """Просит LLM собрать релиз и валидирует ответ Pydantic-схемой."""

    def __init__(self, client: LLMClient, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def generate(
        self,
        *,
        document: DraftDocument,
        tone: PressReleaseTone,
        instruction: str | None = None,
    ) -> PressRelease:
        self._ensure_llm_configured()
        user_prompt = build_press_release_prompt(
            document=document,
            tone=tone,
            instruction=instruction,
        )
        raw = await self._client.complete_json(
            system_prompt=PRESS_RELEASE_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )
        return await self._validate_or_repair(raw, tone=tone)

    async def _validate_or_repair(
        self,
        payload: dict[str, Any],
        *,
        tone: PressReleaseTone,
    ) -> PressRelease:
        prepared = self._prepare_payload(payload, tone=tone)
        try:
            return PressRelease.model_validate(prepared)
        except ValidationError as exc:
            repair_prompt = (
                "Предыдущий JSON пресс-релиза не прошёл валидацию.\n"
                f"JSON:\n{json.dumps(prepared, ensure_ascii=False)}\n"
                f"Ошибки:\n{exc}\n"
                "Верни исправленный полный JSON строго по схеме. Не добавляй "
                "факты, которых нет в исходных данных."
            )
            repaired = await self._client.complete_json(
                system_prompt=PRESS_RELEASE_SYSTEM_PROMPT,
                user_prompt=repair_prompt,
            )
            repaired_payload = self._prepare_payload(repaired, tone=tone)
            try:
                return PressRelease.model_validate(repaired_payload)
            except ValidationError as second_exc:
                raise PressReleaseGenerationError(
                    "LLM не смогла вернуть корректный JSON пресс-релиза"
                ) from second_exc

    def _ensure_llm_configured(self) -> None:
        if not self._settings.llm_enabled or not self._settings.llm_api_key:
            raise PressReleaseGenerationError(
                "LLM не настроена: включите LLM_ENABLED и заполните LLM_API_KEY"
            )

    def _prepare_payload(
        self,
        raw: dict[str, Any],
        *,
        tone: PressReleaseTone,
    ) -> dict[str, Any]:
        payload = dict(raw)
        payload["tone"] = tone.value

        for key in ("body", "key_facts", "hashtags", "missing_info"):
            value = payload.get(key)
            if not isinstance(value, list):
                payload[key] = []
            else:
                payload[key] = [str(item) for item in value if str(item).strip()]

        if not isinstance(payload.get("quote"), dict):
            payload["quote"] = None
        if not isinstance(payload.get("contacts"), dict):
            payload["contacts"] = None

        payload["headline"] = str(payload.get("headline") or "").strip()
        payload["lead"] = str(payload.get("lead") or "").strip()
        return payload
