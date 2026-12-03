"""Сборка описаний внешних ссылок для отчёта."""

from urllib.parse import quote_plus

from ...schemas.review.act_record import ActRecord
from ...schemas.review.normative_reference import NormativeReference
from ...schemas.review.reference_info import ReferenceInfo
from .act_registry import ActRegistry

_SEARCH_BASE = "https://publication.pravo.gov.ru/search?q="
_PORTAL_ROOT = "https://publication.pravo.gov.ru"


class ReferenceInfoBuilder:
    """Сопоставляет ссылки с реестром и добавляет официальный URL."""

    def __init__(self, registry: ActRegistry) -> None:
        self._registry = registry

    def build(self, references: list[NormativeReference]) -> list[ReferenceInfo]:
        return [self._describe(reference) for reference in references]

    def _describe(self, reference: NormativeReference) -> ReferenceInfo:
        record = (
            self._registry.find(reference)
            if reference.number and reference.date
            else None
        )
        official_url, official_url_kind = self._official_url(reference, record)
        return ReferenceInfo(
            id=reference.id,
            act_type=reference.act_type,
            number=reference.number,
            date=reference.date,
            date_text=reference.date_text,
            title=(record.title if record else reference.title),
            registry_title=record.title if record else None,
            issuer=(record.issuer if record else reference.issuer),
            found_in_registry=record is not None,
            status=record.status if record else None,
            edition=record.edition if record else None,
            notes=record.notes if record else None,
            official_url=official_url,
            official_url_kind=official_url_kind,
            unit_id=reference.unit_id,
            path=reference.path,
            page_from=reference.page_from,
            quote=reference.quote,
        )

    def _official_url(
        self,
        reference: NormativeReference,
        record: ActRecord | None,
    ) -> tuple[str, str]:
        if record and record.source_url:
            source = record.source_url.rstrip("/")
            if source and source != _PORTAL_ROOT:
                return record.source_url, "registry"
        query = " ".join(
            part
            for part in (
                reference.act_type,
                reference.date_text,
                f"№ {reference.number}" if reference.number else None,
                reference.title,
            )
            if part
        )
        return f"{_SEARCH_BASE}{quote_plus(query)}", "search"
