"""Поиск ссылки на акт на publication.pravo.gov.ru."""

import re
from urllib.parse import quote_plus

import httpx

from ...schemas.review.normative_reference import NormativeReference
from ...schemas.review.reference_info import ReferenceInfo

_TOKEN_RE = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)


class PublicationActResolver:
    """Ищет акт по номеру, дате или названию на официальном портале."""

    def __init__(
        self,
        *,
        base_url: str = "http://publication.pravo.gov.ru",
        link_base: str = "https://publication.pravo.gov.ru",
        client: httpx.AsyncClient | None = None,
        timeout: float = 15.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._link_base = link_base.rstrip("/")
        self._client = client
        self._timeout = timeout
        self._cache: dict[tuple[str, str, str], ReferenceInfo] = {}

    async def resolve(self, reference: NormativeReference) -> ReferenceInfo:
        key = (
            reference.number or "",
            reference.date.isoformat() if reference.date else "",
            reference.title or "",
        )
        if key in self._cache:
            return self._cache[key]

        if not reference.number and not reference.title:
            info = self._not_found(
                reference,
                "Недостаточно реквизитов для поиска на publication.pravo.gov.ru.",
            )
        else:
            try:
                payload = await self._fetch(reference)
                item = self._match(reference, payload.get("items") or [])
                info = (
                    self._found(reference, item)
                    if item is not None
                    else self._not_found(
                        reference,
                        "На publication.pravo.gov.ru не найдено.",
                    )
                )
            except (httpx.HTTPError, ValueError):
                info = self._not_found(
                    reference,
                    "Не удалось проверить на publication.pravo.gov.ru: "
                    "источник недоступен.",
                )
        self._cache[key] = info
        return info

    async def _fetch(self, reference: NormativeReference) -> dict:
        params: dict[str, str | int] = {
            "PageSize": 10,
            "SortedBy": 0,
        }
        if reference.number:
            params["Number"] = reference.number
            params["NumberSearchType"] = 0
        if reference.date:
            params["DocumentDateFrom"] = reference.date.strftime("%d.%m.%Y")
            params["DocumentDateTo"] = reference.date.strftime("%d.%m.%Y")
        elif reference.title:
            params["Name"] = reference.title

        url = f"{self._base_url}/api/Documents"
        if self._client is not None:
            response = await self._client.get(url, params=params)
            response.raise_for_status()
            return response.json()
        async with httpx.AsyncClient(
            timeout=self._timeout,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "DocFlowAgent/0.1 (+https://github.com/Pavel-test123/hack_ton)"
                )
            },
        ) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            return response.json()

    def _match(
        self,
        reference: NormativeReference,
        items: list[dict],
    ) -> dict | None:
        candidates = items
        if reference.number:
            number = self._normalize_number(reference.number)
            candidates = [
                item
                for item in candidates
                if self._normalize_number(str(item.get("number") or ""))
                == number
            ]
            if reference.date:
                exact = [
                    item
                    for item in candidates
                    if str(item.get("documentDate") or "")[:10]
                    == reference.date.isoformat()
                ]
                if exact:
                    candidates = exact

        if reference.title:
            best = max(
                candidates,
                key=lambda item: self._title_similarity(
                    reference.title or "",
                    str(item.get("name") or item.get("title") or ""),
                ),
                default=None,
            )
            if best is not None and self._title_similarity(
                reference.title,
                str(best.get("name") or best.get("title") or ""),
            ) >= 0.3:
                return best
        return candidates[0] if candidates else None

    def _found(
        self,
        reference: NormativeReference,
        item: dict,
    ) -> ReferenceInfo:
        eo_number = str(item.get("eoNumber") or "")
        if not eo_number:
            return self._not_found(
                reference,
                "Документ найден, но у него нет номера электронного опубликования.",
            )
        return ReferenceInfo(
            id=reference.id,
            act_type=reference.act_type,
            number=reference.number or item.get("number"),
            date=reference.date,
            date_text=reference.date_text,
            title=str(item.get("name") or item.get("title") or reference.title or ""),
            registry_title=None,
            issuer=reference.issuer,
            found_in_registry=True,
            status=None,
            edition=None,
            notes="Найдено на publication.pravo.gov.ru.",
            official_url=f"{self._link_base}/document/{eo_number}",
            official_url_kind="publication",
            source="publication.pravo.gov.ru",
            unit_id=reference.unit_id,
            path=reference.path,
            page_from=reference.page_from,
            quote=reference.quote,
        )

    def _not_found(
        self,
        reference: NormativeReference,
        notes: str,
    ) -> ReferenceInfo:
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
        return ReferenceInfo(
            id=reference.id,
            act_type=reference.act_type,
            number=reference.number,
            date=reference.date,
            date_text=reference.date_text,
            title=reference.title,
            registry_title=None,
            issuer=reference.issuer,
            found_in_registry=False,
            status=None,
            edition=None,
            notes=notes,
            official_url=(
                "https://publication.pravo.gov.ru/search?q="
                + quote_plus(query)
            ),
            official_url_kind="search",
            source="publication.pravo.gov.ru",
            unit_id=reference.unit_id,
            path=reference.path,
            page_from=reference.page_from,
            quote=reference.quote,
        )

    def _normalize_number(self, value: str) -> str:
        return value.replace("–", "-").replace("—", "-").replace(" ", "").upper()

    def _title_similarity(self, first: str | None, second: str | None) -> float:
        if not first or not second:
            return 0.0
        first_tokens = set(_TOKEN_RE.findall(first.casefold()))
        second_tokens = set(_TOKEN_RE.findall(second.casefold()))
        if not first_tokens or not second_tokens:
            return 0.0
        return len(first_tokens & second_tokens) / len(first_tokens | second_tokens)
