"""Файлы проверок: оригинал PDF и исправленная версия."""

import asyncio
from pathlib import Path
from uuid import UUID


class ReviewFileStore:
    """Хранит оригиналы проверенных PDF и сгенерированные DOCX."""

    def __init__(self, root: Path) -> None:
        self._root = root

    async def save_source(self, review_id: UUID, data: bytes) -> Path:
        path = self._root / f"{review_id}.pdf"
        await asyncio.to_thread(self._write, path, data)
        return path

    async def read_source(self, review_id: UUID) -> bytes | None:
        path = self._root / f"{review_id}.pdf"
        if not path.exists():
            return None
        return await asyncio.to_thread(path.read_bytes)

    async def save_fixed(self, review_id: UUID, data: bytes) -> Path:
        path = self._root / f"{review_id}-fixed.docx"
        await asyncio.to_thread(self._write, path, data)
        return path

    def _write(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
