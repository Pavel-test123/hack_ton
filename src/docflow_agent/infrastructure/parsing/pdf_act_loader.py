"""Загрузка PDF в ActDocument: текст, OCR, качество и тип."""

from hashlib import sha256

from ...core.config import Settings
from ...domain.review.document_type_classifier import DocumentTypeClassifier
from ...domain.review.parse_quality_assessor import ParseQualityAssessor
from ...schemas.review.act_document import ActDocument
from ...schemas.review.parse_quality_status import ParseQualityStatus
from .act_normalizer import ActDocumentNormalizer
from .ocr import ocr_pdf_pages
from .pdf import extract_pdf_pages


class PdfActLoader:
    """Оркестрация PDF → страницы → OCR → ActDocument → тип."""

    def __init__(
        self,
        normalizer: ActDocumentNormalizer,
        classifier: DocumentTypeClassifier,
        assessor: ParseQualityAssessor,
        settings: Settings,
    ) -> None:
        self._normalizer = normalizer
        self._classifier = classifier
        self._assessor = assessor
        self._settings = settings

    async def load(
        self,
        data: bytes,
        *,
        source_file: str | None = None,
        source_hash: str | None = None,
        source_url: str | None = None,
    ) -> ActDocument:
        pages = extract_pdf_pages(data)
        warnings: list[str] = []
        ocr_used = False

        if self._settings.ocr_enabled and self._needs_ocr(pages):
            ocr_pages = await ocr_pdf_pages(
                data,
                lang=self._settings.ocr_lang,
                dpi=self._settings.ocr_dpi,
                max_pages=self._settings.ocr_max_pages,
            )
            if any(
                self._assessor.is_readable_page(text) for text in ocr_pages
            ):
                pages, ocr_used = self._merge_pages(pages, ocr_pages)
            else:
                warnings.append("OCR не дал читаемого текста")

        quality = self._assessor.assess(
            pages,
            ocr_used=ocr_used,
            engine="ocr" if ocr_used else None,
            warnings=warnings,
        )
        document = self._normalizer.normalize(
            pages,
            source_file=source_file,
            source_hash=source_hash or f"sha256:{sha256(data).hexdigest()}",
            source_url=source_url,
            parse_quality=quality,
        )
        if any(
            "Не весь текст" in warning
            for warning in document.parse_quality.warnings
        ) and document.parse_quality.status is ParseQualityStatus.OK:
            document.parse_quality = document.parse_quality.model_copy(
                update={"status": ParseQualityStatus.PARTIAL}
            )

        detection = self._classifier.classify(document)
        document.document_type = detection.document_type
        document.type_confidence = detection.confidence
        document.type_evidence = [*detection.evidence, *detection.conflicts]
        return document

    def _needs_ocr(self, pages: list[str]) -> bool:
        if not pages:
            return False
        with_text = sum(1 for page in pages if self._assessor.is_readable_page(page))
        return (with_text / len(pages)) < self._assessor.ok_coverage

    def _merge_pages(
        self,
        pages: list[str],
        ocr_pages: list[str],
    ) -> tuple[list[str], bool]:
        merged = list(pages)
        ocr_used = False
        for index, ocr_text in enumerate(ocr_pages):
            if index >= len(merged):
                break
            if (
                not self._assessor.is_readable_page(merged[index])
                and self._assessor.is_readable_page(ocr_text)
            ):
                merged[index] = ocr_text
                ocr_used = True
        return merged, ocr_used
