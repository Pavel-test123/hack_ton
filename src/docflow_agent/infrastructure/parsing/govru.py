"""Парсер новых документов government.ru.

www.gov.ru — портал-каталог, документы публикуются на government.ru.
"""

import re
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlparse
from xml.etree import ElementTree

from bs4 import BeautifulSoup
from bs4.element import Tag

from ...core.config import Settings
from ...core.logger import get_logger
from ..http.client import HttpClient
from .govru_item import GovRuItem
from .models import ParsedDocument
from .ocr import ocr_pdf
from .pdf import extract_pdf_text

logger = get_logger(__name__)

_DOC_TYPE_RE = re.compile(
    r"\b(Постановление|Распоряжение|Указ|Федеральный конституционный закон|"
    r"Федеральный закон|Приказ|Положение)\b",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"№\s*([0-9A-Za-zА-Яа-яЁё\-/]+)")
_DATE_RE = re.compile(r"\b(\d{2}\.\d{2}\.\d{4})\b")
_ATTACHMENT_EXT = (".pdf", ".docx", ".doc", ".zip", ".rtf", ".odt")


def _parse_rfc_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).date()
    except (TypeError, ValueError):
        return None


def _parse_ru_date(value: str | None) -> date | None:
    if not value:
        return None
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


class GovRuSource:
    source_name = "government.ru"

    def __init__(self, http: HttpClient, settings: Settings) -> None:
        self._http = http
        self._settings = settings
        self._base = "https://government.ru"

    async def list_rss(self) -> list[GovRuItem]:
        try:
            payload = await self._http.get_text(self._settings.govru_rss_url)
        except Exception as exc:  # noqa: BLE001
            logger.warning("government.ru RSS недоступен: %s", exc)
            return []

        try:
            root = ElementTree.fromstring(payload)
        except ElementTree.ParseError as exc:
            logger.warning("Не удалось разобрать RSS government.ru: %s", exc)
            return []

        items: list[GovRuItem] = []
        for node in root.findall("./channel/item"):
            link = (node.findtext("link") or "").strip()
            title = (node.findtext("title") or "").strip()
            if not link or not title:
                continue
            guid = (node.findtext("guid") or link).strip()
            items.append(
                GovRuItem(
                    guid=guid,
                    title=title,
                    link=urljoin(self._base + "/", link),
                    published_at=_parse_rfc_date(node.findtext("pubDate")),
                    description=(node.findtext("description") or "").strip(),
                )
            )
        logger.info("government.ru RSS: %s items", len(items))
        return items

    @staticmethod
    def external_id_for(item: GovRuItem) -> str:
        path = urlparse(item.link).path.strip("/") or item.guid
        return f"government.ru:{path}"

    async def fetch_document(
        self,
        item: GovRuItem,
        *,
        download_pdf: bool = True,
    ) -> tuple[ParsedDocument, bytes | None]:
        html = await self._http.get_text(item.link)
        soup = BeautifulSoup(html, "lxml")

        title_node = soup.find("h1")
        title = title_node.get_text(" ", strip=True) if title_node else item.title

        main = self._find_main_text(soup)
        page_text = main.get_text("\n", strip=True) if main else ""
        page_text = page_text.strip()

        doc_type_match = _DOC_TYPE_RE.search(title)
        number_match = _NUMBER_RE.search(title)
        date_match = _DATE_RE.search(title)

        attachments: list[str] = []
        for anchor in soup.find_all("a", href=True):
            href = str(anchor["href"]).strip()
            if href.lower().endswith(_ATTACHMENT_EXT):
                attachments.append(urljoin(item.link, href))
        attachments = list(dict.fromkeys(attachments))

        pdf_bytes: bytes | None = None
        text = page_text
        mime_type = "text/html"
        file_url = next((url for url in attachments if url.lower().endswith(".pdf")), None)
        if download_pdf and file_url:
            try:
                pdf_bytes = await self._http.get_bytes(file_url)
                if pdf_bytes.startswith(b"%PDF"):
                    pdf_text, _pages = extract_pdf_text(pdf_bytes)
                    if not pdf_text and self._settings.ocr_enabled:
                        pdf_text = await ocr_pdf(
                            pdf_bytes,
                            lang=self._settings.ocr_lang,
                            dpi=self._settings.ocr_dpi,
                            max_pages=self._settings.ocr_max_pages,
                        )
                    if len(pdf_text) > len(text):
                        text = pdf_text
                    mime_type = "application/pdf"
                else:
                    pdf_bytes = None
            except Exception as exc:  # noqa: BLE001
                logger.warning("Не удалось скачать PDF %s: %s", file_url, exc)

        document = ParsedDocument(
            source=self.source_name,
            external_id=self.external_id_for(item),
            title=title,
            doc_type=doc_type_match.group(1) if doc_type_match else None,
            number=number_match.group(1) if number_match else None,
            document_date=_parse_ru_date(date_match.group(1)) if date_match else None,
            publish_date=item.published_at,
            authority="Правительство Российской Федерации",
            region="Российская Федерация",
            url=item.link,
            file_url=file_url,
            mime_type=mime_type,
            text=text or None,
            needs_ocr=not bool(text),
            has_attachments=bool(attachments),
            raw_meta={
                "guid": item.guid,
                "description": item.description,
                "attachments": attachments,
            },
        )
        return document, pdf_bytes

    @staticmethod
    def _find_main_text(soup: BeautifulSoup) -> Tag | None:
        selectors = (
            "article",
            ".document__text",
            ".document-text",
            ".js-document-text",
            "main",
            ".content",
        )
        candidates: list[Tag] = []
        for selector in selectors:
            candidates.extend(soup.select(selector))
        if not candidates:
            return soup.body
        return max(candidates, key=lambda node: len(node.get_text(strip=True)))
