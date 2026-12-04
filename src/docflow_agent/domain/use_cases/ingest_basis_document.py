"""Загрузка пользовательского документа в общую библиотеку."""

import hashlib
import re
from datetime import date, datetime
from pathlib import Path

from ...core.exceptions.documents import DocumentParseError
from ...core.exceptions.unsupported_document_format import UnsupportedDocumentFormat
from ...infrastructure.parsing.models import ParsedDocument
from ...infrastructure.parsing.pdf_act_loader import PdfActLoader
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.repositories.document_repository import DocumentRepository
from ...infrastructure.storage.local import LocalFileStorage
from ...schemas.document_read import DocumentRead
from ...schemas.review.act_metadata import ActMetadata
from .extract_draft_example import ExtractDraftExampleUseCase

_SOURCE = "user_upload"
_DOC_TYPES = (
    "ПОСТАНОВЛЕНИЕ",
    "РАСПОРЯЖЕНИЕ",
    "УКАЗ",
    "ЗАКОН",
    "ПРИКАЗ",
)
_MONTHS = {
    "января": 1,
    "февраля": 2,
    "марта": 3,
    "апреля": 4,
    "мая": 5,
    "июня": 6,
    "июля": 7,
    "августа": 8,
    "сентября": 9,
    "октября": 10,
    "ноября": 11,
    "декабря": 12,
}
_DATE_DOTTED_RE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b")
_DATE_ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DATE_WORD_RE = re.compile(
    r"\b(\d{1,2})\s+([а-яё]+)\s+(\d{4})(?:\s*(?:года|г\.))?",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(
    r"(?:№|N)\s*([0-9]+(?:-[А-Яа-яЁёA-Za-z]+)?)",
    re.IGNORECASE,
)


class IngestBasisDocumentUseCase:
    """Читает файл, сохраняет его и возвращает карточку документа."""

    def __init__(
        self,
        database: Database,
        storage: LocalFileStorage,
        pdf_loader: PdfActLoader,
        example_loader: ExtractDraftExampleUseCase,
    ) -> None:
        self._database = database
        self._storage = storage
        self._pdf_loader = pdf_loader
        self._example_loader = example_loader

    async def execute(self, data: bytes, filename: str) -> DocumentRead:
        suffix = Path(filename).suffix.lower()
        if suffix not in {".pdf", ".docx", ".txt", ".md"}:
            raise UnsupportedDocumentFormat(
                "Поддерживаются PDF, DOCX, TXT и MD"
            )

        metadata, text = await self._extract(data, filename, suffix)
        text = text.strip()
        if not text:
            raise DocumentParseError("В документе не найден текст")

        lines = [line.strip() for line in text.splitlines() if line.strip()]
        title = (metadata.title or self._fallback_title(lines, filename)).strip()
        if not title:
            title = Path(filename).stem or "Документ-основание"

        document_date = (
            self._parse_date(metadata.document_date)
            or self._fallback_date(lines)
        )
        authority = metadata.issuer or self._fallback_authority(lines)
        doc_type = metadata.printed_kind or self._fallback_doc_type(lines)
        number = (
            metadata.registration_number
            or self._fallback_number(lines)
        )
        region = (
            "Калининградская область"
            if "калининград" in f"{authority or ''} {title} {text[:2000]}".casefold()
            else None
        )
        digest = hashlib.sha256(data).hexdigest()
        external_id = f"{_SOURCE}-{digest}"
        mime_type = self._mime_type(suffix)

        stored = await self._storage.save(
            external_id,
            data,
            published=document_date,
            suffix=suffix,
        )
        parsed = ParsedDocument(
            source=_SOURCE,
            external_id=external_id,
            title=title,
            doc_type=doc_type,
            number=number,
            document_date=document_date,
            publish_date=document_date,
            authority=authority,
            region=region,
            mime_type=mime_type,
            text=text,
            raw_meta={
                "filename": filename,
                "uploaded": True,
            },
        )

        async with self._database.session() as session:
            document, _ = await DocumentRepository(session).upsert(
                parsed,
                stored,
            )
            file_url = f"/api/v1/documents/{document.id}/file"
            document.file_url = file_url
            document.url = file_url
            result = DocumentRead.model_validate(document)

        return result

    async def _extract(
        self,
        data: bytes,
        filename: str,
        suffix: str,
    ) -> tuple[ActMetadata, str]:
        if suffix == ".pdf":
            document = await self._pdf_loader.load(data, source_file=filename)
            text = "\n".join(unit.text for unit in document.units if unit.text)
            return document.metadata, text

        example = await self._example_loader.execute(data, filename)
        return ActMetadata(), example.text

    def _fallback_title(self, lines: list[str], filename: str) -> str:
        for line in lines[:40]:
            if re.match(r"^(О|Об)\s+", line, re.IGNORECASE):
                return line
        return Path(filename).stem

    def _fallback_authority(self, lines: list[str]) -> str | None:
        markers = ("ПРАВИТЕЛЬСТВО", "ГУБЕРНАТОР", "ДУМА", "МИНИСТЕРСТВО")
        for line in lines[:20]:
            upper = line.upper()
            if any(marker in upper for marker in markers):
                return line
        return None

    def _fallback_doc_type(self, lines: list[str]) -> str | None:
        for line in lines[:20]:
            upper = line.upper().strip()
            for doc_type in _DOC_TYPES:
                if upper == doc_type or upper.startswith(f"{doc_type} "):
                    return doc_type
        return None

    def _fallback_number(self, lines: list[str]) -> str | None:
        header = "\n".join(self._header_lines(lines))
        match = _NUMBER_RE.search(header)
        return match.group(1) if match else None

    def _fallback_date(self, lines: list[str]) -> date | None:
        header = "\n".join(self._header_lines(lines))
        return self._parse_date(header)

    def _header_lines(self, lines: list[str]) -> list[str]:
        for index, line in enumerate(lines[:80]):
            if re.match(r"^(О|Об)\s+", line, re.IGNORECASE):
                return lines[:index]
        return lines[:8]

    def _parse_date(self, value: str | None) -> date | None:
        if not value:
            return None
        cleaned = value.strip()

        match = _DATE_WORD_RE.search(cleaned)
        if match:
            day, month_name, year = match.groups()
            month = _MONTHS.get(month_name.casefold())
            if month:
                return self._safe_date(int(year), month, int(day))

        match = _DATE_DOTTED_RE.search(cleaned)
        if match:
            day, month, year = match.groups()
            return self._safe_date(int(year), int(month), int(day))

        match = _DATE_ISO_RE.search(cleaned)
        if match:
            year, month, day = match.groups()
            return self._safe_date(int(year), int(month), int(day))

        for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
            try:
                return datetime.strptime(cleaned, fmt).date()
            except ValueError:
                continue
        return None

    def _safe_date(self, year: int, month: int, day: int) -> date | None:
        try:
            return date(year, month, day)
        except ValueError:
            return None

    def _mime_type(self, suffix: str) -> str:
        if suffix == ".pdf":
            return "application/pdf"
        if suffix == ".docx":
            return (
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            )
        return "text/plain"
