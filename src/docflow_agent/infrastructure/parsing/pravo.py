"""Клиент официального портала правовой информации.

Документация API: http://publication.pravo.gov.ru/help
"""

import re
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ...core.config import Settings
from ...core.logger import get_logger
from ..http.client import HttpClient
from .models import ParsedDocument
from .ocr import ocr_pdf
from .pdf import extract_pdf_text
from .pravo_item import PravoListItem

logger = get_logger(__name__)

_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_WS_RE = re.compile(r"[ \t]+")
_EMPTY_LINES_RE = re.compile(r"\n{3,}")


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    value = _BR_RE.sub("\n", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = _WS_RE.sub(" ", value)
    value = _EMPTY_LINES_RE.sub("\n\n", value)
    return value.strip()


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    value = value.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


class PravoSource:
    source_name = "pravo.gov.ru"

    def __init__(self, http: HttpClient, settings: Settings) -> None:
        self._http = http
        self._settings = settings
        self._base = settings.pravo_base_url.rstrip("/")

    async def list_by_date(self, block: str, day: date) -> list[PravoListItem]:
        items: list[PravoListItem] = []
        page = 1
        while page <= self._settings.sync_max_pages:
            params: dict[str, Any] = {
                "Block": block,
                "PeriodType": "day",
                "Date": day.strftime("%d.%m.%Y"),
                "PageSize": 200,
                "Index": page,
            }
            data = await self._http.get_json(f"{self._base}/api/Documents", params=params)
            batch = data.get("items") or []
            for raw in batch:
                eo_number = raw.get("eoNumber")
                if eo_number:
                    items.append(PravoListItem(eo_number=eo_number, block=block, raw=raw))

            pages_total = int(data.get("pagesTotalCount") or 0)
            if page >= pages_total or not batch:
                break
            page += 1

        logger.info("pravo block=%s date=%s: %s docs", block, day, len(items))
        return items

    async def list_new(
        self,
        blocks: list[str] | None = None,
        lookback_days: int | None = None,
    ) -> list[PravoListItem]:
        blocks = blocks or self._settings.pravo_block_list
        lookback = lookback_days or self._settings.sync_lookback_days
        try:
            tz = ZoneInfo(self._settings.timezone)
        except ZoneInfoNotFoundError:
            tz = UTC
        today = datetime.now(tz).date()

        seen: set[str] = set()
        result: list[PravoListItem] = []
        for offset in range(lookback):
            day = today - timedelta(days=offset)
            for block in blocks:
                for item in await self.list_by_date(block, day):
                    if item.eo_number in seen:
                        continue
                    seen.add(item.eo_number)
                    result.append(item)
                    if len(result) >= self._settings.sync_max_documents_per_run:
                        return result
        return result

    async def fetch_document(
        self,
        item: PravoListItem,
        *,
        download_pdf: bool = True,
    ) -> tuple[ParsedDocument, bytes | None]:
        detail = await self._http.get_json(
            f"{self._base}/api/Document",
            params={"eoNumber": item.eo_number},
        )

        doc_type = (detail.get("documentType") or {}).get("name")
        authorities = detail.get("signatoryAuthorities") or []
        authority = next(
            (entry.get("name") for entry in authorities if entry.get("isMain")),
            authorities[0].get("name") if authorities else None,
        )

        title = clean_text(
            detail.get("name") or detail.get("complexName") or item.raw.get("title")
        )
        region = (
            self._settings.pravo_region_name
            if item.block == "region39"
            else "Российская Федерация"
        )

        pdf_bytes: bytes | None = None
        text: str | None = None
        if download_pdf:
            try:
                pdf_bytes = await self._http.get_bytes(
                    f"{self._base}/file/pdf",
                    params={"eoNumber": item.eo_number},
                )
                if pdf_bytes.startswith(b"%PDF"):
                    text, _pages = extract_pdf_text(pdf_bytes)
                    if not text and self._settings.ocr_enabled:
                        text = await ocr_pdf(
                            pdf_bytes,
                            lang=self._settings.ocr_lang,
                            dpi=self._settings.ocr_dpi,
                            max_pages=self._settings.ocr_max_pages,
                        )
                else:
                    pdf_bytes = None
            except Exception as exc:  # noqa: BLE001
                logger.warning("Не удалось скачать/прочитать PDF %s: %s", item.eo_number, exc)
        needs_ocr = not bool(text)

        document = ParsedDocument(
            source=self.source_name,
            external_id=item.eo_number,
            title=title or item.eo_number,
            doc_type=doc_type,
            number=detail.get("number") or item.raw.get("number"),
            document_date=parse_date(detail.get("documentDate")),
            publish_date=parse_date(detail.get("publishDateShort")),
            authority=authority,
            region=region,
            url=f"{self._base}/Document/View/{item.eo_number}",
            file_url=f"{self._base}/file/pdf?eoNumber={item.eo_number}",
            mime_type="application/pdf" if pdf_bytes else None,
            text=text,
            needs_ocr=needs_ocr,
            has_attachments=bool(detail.get("zipFileLength")),
            raw_meta={
                "block": item.block,
                "eoNumber": item.eo_number,
                "jdRegNumber": detail.get("jdRegNumber"),
                "jdRegDate": detail.get("jdRegDate"),
                "pagesCount": detail.get("pagesCount"),
                "zipFileLength": detail.get("zipFileLength"),
                "hasSvg": detail.get("hasSvg"),
                "documentType": detail.get("documentType"),
                "signatoryAuthorities": authorities,
            },
        )
        return document, pdf_bytes
