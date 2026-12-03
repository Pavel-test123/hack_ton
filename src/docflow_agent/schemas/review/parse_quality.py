"""Качество извлечения PDF: текстовый слой, OCR и предупреждения."""

from pydantic import BaseModel, Field

from .parse_quality_status import ParseQualityStatus


class ParseQuality(BaseModel):
    """Техническое качество парсинга, отдельное от качества самого акта."""

    status: ParseQualityStatus = ParseQualityStatus.OK
    ocr_used: bool = False
    engine: str | None = None
    pages_total: int = Field(default=0, ge=0)
    pages_with_text: int = Field(default=0, ge=0)
    text_coverage: float = Field(default=0.0, ge=0.0, le=1.0)
    low_confidence_units: int = Field(default=0, ge=0)
    warnings: list[str] = Field(default_factory=list)
