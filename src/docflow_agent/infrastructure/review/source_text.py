"""Извлечение текста оригинала для сборки исправленной версии."""

from ...core.config import Settings
from ...domain.review.parse_quality_assessor import ParseQualityAssessor
from ..parsing.ocr import ocr_pdf_pages
from ..parsing.pdf import extract_pdf_pages


async def extract_source_text(data: bytes, settings: Settings) -> str:
    """Возвращает текст PDF, при необходимости подключая OCR."""
    pages = extract_pdf_pages(data)
    if not pages:
        return ""

    assessor = ParseQualityAssessor()
    if settings.ocr_enabled and _needs_ocr(pages, assessor):
        ocr_pages = await ocr_pdf_pages(
            data,
            lang=settings.ocr_lang,
            dpi=settings.ocr_dpi,
            max_pages=settings.ocr_max_pages,
        )
        pages = _merge_pages(pages, ocr_pages, assessor)

    return "\n\n".join(page.strip() for page in pages if page.strip()).strip()


def _needs_ocr(pages: list[str], assessor: ParseQualityAssessor) -> bool:
    readable = sum(1 for page in pages if assessor.is_readable_page(page))
    return (readable / len(pages)) < assessor.ok_coverage


def _merge_pages(
    pages: list[str],
    ocr_pages: list[str],
    assessor: ParseQualityAssessor,
) -> list[str]:
    merged = list(pages)
    for index, ocr_text in enumerate(ocr_pages):
        if index >= len(merged):
            break
        if (
            not assessor.is_readable_page(merged[index])
            and assessor.is_readable_page(ocr_text)
        ):
            merged[index] = ocr_text
    return merged
