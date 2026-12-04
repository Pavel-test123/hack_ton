"""Извлечение текста примера документа для генерации проекта."""

import asyncio
from io import BytesIO
from pathlib import Path

from docx import Document as DocxDocument

from ...core.exceptions.unsupported_document_format import UnsupportedDocumentFormat
from ...infrastructure.parsing.pdf_act_loader import PdfActLoader
from ...schemas.drafts.draft_example import DraftExample

_MAX_CHARS = 30_000


class ExtractDraftExampleUseCase:
    """Поддерживает PDF, DOCX и TXT и возвращает читаемый текст."""

    def __init__(self, loader: PdfActLoader) -> None:
        self._loader = loader

    async def execute(self, data: bytes, filename: str) -> DraftExample:
        suffix = Path(filename).suffix.lower()
        if suffix == ".pdf":
            document = await self._loader.load(data, source_file=filename)
            text = "\n".join(unit.text for unit in document.units if unit.text)
        elif suffix == ".docx":
            text = await asyncio.to_thread(self._read_docx, data)
        elif suffix in {".txt", ".md"}:
            text = data.decode("utf-8", errors="replace")
        else:
            raise UnsupportedDocumentFormat(
                "Поддерживаются PDF, DOCX, TXT и MD"
            )

        text = text.lstrip("\ufeff").strip()[:_MAX_CHARS]
        if not text:
            raise UnsupportedDocumentFormat("В примере не найден текст")
        return DraftExample(filename=filename, text=text, chars=len(text))

    def _read_docx(self, data: bytes) -> str:
        document = DocxDocument(BytesIO(data))
        return "\n".join(
            paragraph.text.strip()
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        )
