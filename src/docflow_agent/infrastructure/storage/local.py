"""Локальное файловое хранилище оригиналов документов."""

import asyncio
import hashlib
import re
from datetime import date
from pathlib import Path

from .stored_file import StoredFile

_SAFE = re.compile(r"[^a-zA-Z0-9._-]+")


class LocalFileStorage:
    def __init__(self, root: Path) -> None:
        self._root = root

    @property
    def root(self) -> Path:
        return self._root

    def _build_path(self, external_id: str, published: date | None, suffix: str) -> Path:
        safe_id = _SAFE.sub("_", external_id)[:120]
        day = published or date.today()
        suffix = suffix if suffix.startswith(".") else f".{suffix}"
        return self._root / f"{day:%Y}" / f"{day:%m}" / f"{safe_id}{suffix}"

    async def save(
        self,
        external_id: str,
        data: bytes,
        *,
        published: date | None = None,
        suffix: str = ".pdf",
    ) -> StoredFile:
        path = self._build_path(external_id, published, suffix)
        path.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(path.write_bytes, data)
        digest = hashlib.sha256(data).hexdigest()
        return StoredFile(path=str(path), sha256=digest, size=len(data))

    async def read(self, path: str) -> bytes:
        return await asyncio.to_thread(Path(path).read_bytes)
