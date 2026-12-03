"""Клиент OpenAI-совместимого LLM API."""

import json
from typing import Any

import httpx

from ...core.config import Settings
from ...core.exceptions.llm_error import LLMError
from ...core.exceptions.llm_timeout import LLMTimeout


class LLMClient:
    """Минимальный клиент для получения JSON-ответа от языковой модели."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.llm_timeout_seconds),
        )

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        """Отправляет запрос и возвращает разобранный JSON-объект."""
        if not self._settings.llm_api_key:
            raise LLMError("Не задан LLM_API_KEY")

        payload: dict[str, Any] = {
            "model": self._settings.llm_model,
            "temperature": self._settings.llm_temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self._settings.llm_api_key}",
            "Content-Type": "application/json",
        }

        try:
            response = await self._client.post(
                self._url,
                headers=headers,
                json=payload,
            )
        except httpx.TimeoutException as exc:
            raise LLMTimeout() from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"LLM недоступна: {exc}") from exc

        if response.status_code >= 400:
            raise LLMError(
                f"LLM вернула HTTP {response.status_code}: {response.text[:300]}"
            )

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError("LLM вернула ответ неизвестного формата") from exc

        if not isinstance(content, str):
            raise LLMError("LLM вернула пустой ответ")
        return self._extract_json(content)

    async def close(self) -> None:
        await self._client.aclose()

    def _extract_json(self, content: str) -> dict[str, Any]:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:]

        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise LLMError("LLM вернула ответ без JSON-объекта")

        try:
            payload = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise LLMError("Не удалось разобрать JSON от LLM") from exc

        if not isinstance(payload, dict):
            raise LLMError("LLM вернула JSON, который не является объектом")
        return payload
