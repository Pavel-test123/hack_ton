"""Загрузка каталога требований из JSON."""

import json
from pathlib import Path

from ...schemas.review.requirements_document import RequirementsDocument


class RequirementsCatalog:
    """Читает requirements.json и валидирует его Pydantic-схемой."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or Path(__file__).parent / "requirements.json"

    def load(self) -> RequirementsDocument:
        payload = json.loads(self._path.read_text(encoding="utf-8"))
        return RequirementsDocument.model_validate(payload)
