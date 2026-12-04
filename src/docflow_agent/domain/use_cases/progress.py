"""Общий тип callback-а прогресса для use case и WebSocket."""

from collections.abc import Awaitable, Callable

ProgressCallback = Callable[[str, int, str], Awaitable[None]]


async def emit_progress(
    progress: ProgressCallback | None,
    stage: str,
    percent: int,
    message: str,
) -> None:
    if progress is not None:
        await progress(stage, percent, message)
