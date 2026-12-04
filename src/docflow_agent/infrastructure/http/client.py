"""Async HTTP-клиент с ограничением частоты и повторами."""

# ruff: noqa: ANN401

import asyncio
import time
from typing import Any

import httpx

from ...core.config import Settings
from ...core.logger import get_logger

logger = get_logger(__name__)


class HttpClient:
    """Небольшая обёртка над httpx.

    - ограничивает число запросов в секунду;
    - повторяет запросы при сетевых ошибках и 5xx;
    - не повторяет 4xx.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._min_interval = (
            1.0 / settings.http_rate_limit_rps
            if settings.http_rate_limit_rps > 0
            else 0.0
        )
        self._last_request_at = 0.0
        self._rate_lock = asyncio.Lock()
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.http_timeout_seconds),
            follow_redirects=True,
            headers={"User-Agent": settings.user_agent},
        )

    async def _throttle(self) -> None:
        if self._min_interval <= 0:
            return
        async with self._rate_lock:
            now = time.monotonic()
            wait_for = self._min_interval - (now - self._last_request_at)
            if wait_for > 0:
                await asyncio.sleep(wait_for)
            self._last_request_at = time.monotonic()

    async def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        last_error: Exception | None = None
        for attempt in range(1, 4):
            await self._throttle()
            try:
                response = await self._client.request(method, url, **kwargs)
                if response.status_code >= 500:
                    response.raise_for_status()
                if response.status_code >= 400:
                    response.raise_for_status()
                return response
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_error = exc
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if status is not None and 400 <= status < 500:
                    raise
                if attempt >= 3:
                    raise
                delay = 2 ** (attempt - 1)
                logger.warning(
                    "HTTP %s %s failed (attempt %s/3): %s; retry in %ss",
                    method,
                    url,
                    attempt,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)
        raise last_error or RuntimeError("HTTP request failed")

    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("GET", url, **kwargs)

    async def get_json(self, url: str, **kwargs: Any) -> Any:
        response = await self.get(url, **kwargs)
        return response.json()

    async def get_text(self, url: str, **kwargs: Any) -> str:
        response = await self.get(url, **kwargs)
        return response.text

    async def get_bytes(
        self,
        url: str,
        *,
        max_bytes: int | None = None,
        **kwargs: Any,
    ) -> bytes:
        response = await self.get(url, **kwargs)
        limit = max_bytes or self._settings.max_download_bytes
        content_length = response.headers.get("content-length")
        if content_length and int(content_length) > limit:
            raise ValueError(f"Файл слишком большой: {content_length} байт")
        data = response.content
        if len(data) > limit:
            raise ValueError(f"Файл слишком большой: {len(data)} байт")
        return data

    @property
    def raw_client(self) -> httpx.AsyncClient:
        return self._client

    async def close(self) -> None:
        await self._client.aclose()
