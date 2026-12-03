"""Оценка качества извлечения текста из PDF."""

from ...schemas.review.parse_quality import ParseQuality
from ...schemas.review.parse_quality_status import ParseQualityStatus


class ParseQualityAssessor:
    """Считает покрытие страниц и отделяет качество парсинга от качества акта."""

    min_page_chars: int = 20
    min_letter_ratio: float = 0.35
    ok_coverage: float = 0.8

    def is_readable_page(self, page: str) -> bool:
        text = page.strip()
        if len(text) < self.min_page_chars:
            return False
        letters = sum(1 for char in text if char.isalpha())
        return letters / len(text) >= self.min_letter_ratio

    def assess(
        self,
        pages: list[str],
        *,
        ocr_used: bool = False,
        engine: str | None = None,
        warnings: list[str] | None = None,
    ) -> ParseQuality:
        total = len(pages)
        pages_with_text = sum(1 for page in pages if self.is_readable_page(page))
        coverage = round(pages_with_text / total, 4) if total else 0.0

        if total == 0:
            status = ParseQualityStatus.FAILED
        elif pages_with_text == 0:
            status = ParseQualityStatus.FAILED
        elif coverage < self.ok_coverage:
            status = ParseQualityStatus.PARTIAL
        else:
            status = ParseQualityStatus.OK

        messages = list(warnings or [])
        if total == 0:
            messages.append("PDF не содержит страниц")
        elif pages_with_text == 0:
            messages.append("Текст не извлечён ни с одной страницы")
        elif coverage < self.ok_coverage:
            messages.append(
                f"Текст извлечён только с {pages_with_text} из {total} страниц"
            )
        if ocr_used:
            messages.append("Использован OCR: возможны ошибки распознавания")

        return ParseQuality(
            status=status,
            ocr_used=ocr_used,
            engine=engine,
            pages_total=total,
            pages_with_text=pages_with_text,
            text_coverage=coverage,
            warnings=list(dict.fromkeys(messages)),
        )
