"""Загрузка корпуса внешних норм."""

import json
from pathlib import Path

from ...schemas.review.norm_corpus_document import NormCorpusDocument


class NormCorpusCatalog:
    """Читает norm_corpus.json и валидирует корпус."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or Path(__file__).parent / "norm_corpus.json"

    def load(self) -> NormCorpusDocument:
        payload = json.loads(self._path.read_text(encoding="utf-8"))
        return NormCorpusDocument.model_validate(payload)
