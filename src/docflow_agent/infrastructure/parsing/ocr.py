"""OCR сканированных PDF.

На Windows используется встроенный Windows OCR (winocr), в Docker — Tesseract.
Обе реализации читают все страницы, если max_pages <= 0.
"""

import asyncio
import sys
from typing import Any

from ...core.logger import get_logger

logger = get_logger(__name__)


async def ocr_pdf_pages(
    data: bytes,
    *,
    lang: str = "rus+eng",
    dpi: int = 200,
    max_pages: int = 0,
) -> list[str]:
    """Распознаёт PDF постранично.

    Возвращает список текстов страниц. Если OCR недоступен, возвращает пустой
    список — вызывающий код должен сохранить исходные страницы.
    """
    try:
        import pymupdf
        from PIL import Image
    except ImportError as exc:  # pragma: no cover
        logger.warning("OCR недоступен: %s", exc)
        return []

    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Не удалось открыть PDF для OCR: %s", exc)
        return []

    try:
        images = _page_images(document, Image, dpi=dpi, max_pages=max_pages)
        if not images:
            return []

        tesseract_ready = _tesseract_ready()
        if tesseract_ready:
            try:
                return await asyncio.to_thread(_ocr_tesseract_pages, images, lang)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Tesseract OCR не удался, пробую Windows OCR: %s", exc)

        if sys.platform == "win32":
            try:
                return await _ocr_windows_pages(images, lang)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Windows OCR не удался: %s", exc)

        return ["" for _ in images]
    finally:
        document.close()


async def ocr_pdf(
    data: bytes,
    *,
    lang: str = "rus+eng",
    dpi: int = 200,
    max_pages: int = 0,
) -> str:
    """Распознаёт PDF и возвращает полный текст."""
    pages = await ocr_pdf_pages(
        data,
        lang=lang,
        dpi=dpi,
        max_pages=max_pages,
    )
    return "\n".join(pages).strip()


def _page_images(
    document: Any,
    image_module: Any,
    *,
    dpi: int,
    max_pages: int,
) -> list[Any]:
    images = []
    for index, page in enumerate(document):
        if max_pages > 0 and index >= max_pages:
            break
        pixmap = page.get_pixmap(dpi=dpi)
        images.append(
            image_module.frombytes(
                "RGB",
                (pixmap.width, pixmap.height),
                pixmap.samples,
            )
        )
    return images


def _tesseract_ready() -> bool:
    try:
        import pytesseract
    except ImportError:
        return False
    try:
        pytesseract.get_tesseract_version()
    except Exception:  # noqa: BLE001
        return False
    return True


def _ocr_tesseract_pages(images: list[Any], lang: str) -> list[str]:
    import pytesseract

    return [
        pytesseract.image_to_string(image, lang=lang).strip()
        for image in images
    ]


async def _ocr_windows_pages(images: list[Any], lang: str) -> list[str]:
    import winocr

    windows_lang = "ru" if "ru" in lang.lower() else "en-US"
    texts: list[str] = []
    for image in images:
        result = await winocr.recognize_pil(image, windows_lang)
        if isinstance(result, dict):
            texts.append(str(result.get("text", "")).strip())
        else:
            texts.append(str(getattr(result, "text", "")).strip())
    return texts
