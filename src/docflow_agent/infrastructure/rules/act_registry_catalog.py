"""Загрузка локального реестра актов."""

import json
from pathlib import Path

from ...schemas.review.act_registry_document import ActRegistryDocument


class ActRegistryCatalog:
    """Читает acts.json и валидирует реестр Pydantic-схемой."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or Path(__file__).parent / "acts.json"

    def load(self) -> ActRegistryDocument:
        payload = json.loads(self._path.read_text(encoding="utf-8"))
        return ActRegistryDocument.model_validate(payload)
