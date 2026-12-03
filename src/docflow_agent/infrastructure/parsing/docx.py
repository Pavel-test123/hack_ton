"""Извлечение текста из DOCX."""

import io

from docx import Document as DocxDocument

from ...core.exceptions.documents import DocumentParseError


def extract_docx_text(data: bytes) -> str:
    if not data:
        raise DocumentParseError("Пустой DOCX-файл")

    try:
        document = DocxDocument(io.BytesIO(data))
        parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text]
        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts).strip()
    except Exception as exc:  # noqa: BLE001
        raise DocumentParseError(f"Не удалось прочитать DOCX: {exc}") from exc
