"""Извлечение текста из PDF."""

import io

from pypdf import PdfReader

from ...core.exceptions.documents import DocumentParseError


def extract_pdf_pages(data: bytes) -> list[str]:
    """Возвращает текст по страницам.

    Для сканов страницы могут быть пустыми — тогда вызывающий код решает,
    нужен ли OCR. Пустой список означает, что в PDF не было страниц.
    """
    if not data:
        raise DocumentParseError("Пустой PDF-файл")

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:  # noqa: BLE001
                raise DocumentParseError("PDF защищён паролем") from exc

        pages: list[str] = []
        for page in reader.pages:
            try:
                pages.append(page.extract_text() or "")
            except Exception:  # noqa: BLE001
                pages.append("")
        return pages
    except DocumentParseError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise DocumentParseError(f"Не удалось прочитать PDF: {exc}") from exc


def extract_pdf_text(data: bytes) -> tuple[str, int]:
    """Возвращает (текст, количество страниц).

    Для сканов текст может быть пустым — тогда вызывающий код ставит needs_ocr.
    """
    pages = extract_pdf_pages(data)
    return "\n".join(pages).strip(), len(pages)
