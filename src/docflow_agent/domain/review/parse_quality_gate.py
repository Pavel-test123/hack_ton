"""Гейт, который не даёт проверять документ по плохому OCR."""

from ...schemas.review.parse_quality import ParseQuality
from ...schemas.review.parse_quality_decision import ParseQualityDecision
from ...schemas.review.parse_quality_mode import ParseQualityMode
from ...schemas.review.parse_quality_status import ParseQualityStatus


class ParseQualityGate:
    """Превращает качество парсинга в режим проверки."""

    def decide(self, quality: ParseQuality) -> ParseQualityDecision:
        if quality.status is ParseQualityStatus.FAILED:
            return ParseQualityDecision(
                allowed=False,
                mode=ParseQualityMode.BLOCKED,
                reasons=[
                    "Парсинг ненадёжен: проверки по тексту не запускаются.",
                    *quality.warnings,
                ],
            )
        if quality.status is ParseQualityStatus.PARTIAL:
            return ParseQualityDecision(
                allowed=True,
                mode=ParseQualityMode.LIMITED,
                reasons=[
                    "Проверка ограничена: часть страниц распознана ненадёжно.",
                    *quality.warnings,
                ],
            )
        return ParseQualityDecision(
            allowed=True,
            mode=ParseQualityMode.FULL,
            reasons=list(quality.warnings),
        )
