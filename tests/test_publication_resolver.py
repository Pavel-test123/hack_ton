from datetime import date

import httpx
import pytest

from docflow_agent.domain.review.reference_extractor import ReferenceExtractor
from docflow_agent.domain.use_cases.review_references import ReviewReferencesUseCase
from docflow_agent.infrastructure.parsing.publication_resolver import (
    PublicationActResolver,
)
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_unit import ActUnit
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.finding_severity import FindingSeverity
from docflow_agent.schemas.review.normative_reference import NormativeReference
from docflow_agent.schemas.review.reference_info import ReferenceInfo

_REFERENCE_TEXT = (
    "В соответствии с Федеральным законом от 27 июля 2006 года "
    "№ 149-ФЗ «Об информации, информационных технологиях и о защите "
    "информации» установить порядок."
)


def _reference() -> NormativeReference:
    return NormativeReference(
        id="REF-001",
        act_type="Федеральный закон",
        number="149-ФЗ",
        date=date(2006, 7, 27),
        date_text="27 июля 2006 года",
        title="Об информации, информационных технологиях и о защите информации",
        quote=_REFERENCE_TEXT,
    )


def _document(text: str = _REFERENCE_TEXT) -> ActDocument:
    return ActDocument(
        units=[
            ActUnit(
                id="u-1",
                kind=ActUnitKind.PREAMBLE,
                text=text,
                page_from=1,
                path="/preamble",
            )
        ]
    )


def _info(found: bool, reference: NormativeReference) -> ReferenceInfo:
    return ReferenceInfo(
        id=reference.id,
        act_type=reference.act_type,
        number=reference.number,
        date=reference.date,
        date_text=reference.date_text,
        title=reference.title,
        found_in_registry=found,
        official_url=(
            "https://publication.pravo.gov.ru/document/0001200607270014"
            if found
            else "https://publication.pravo.gov.ru/search?q=149-%D0%A4%D0%97"
        ),
        official_url_kind="publication" if found else "search",
        source="publication.pravo.gov.ru",
        quote=reference.quote,
    )


@pytest.mark.asyncio
async def test_resolver_returns_official_card_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("Number") == "149-ФЗ"
        assert request.url.params.get("DocumentDateFrom") == "27.07.2006"
        assert request.url.params.get("DocumentDateTo") == "27.07.2006"
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "eoNumber": "0001200607270014",
                        "number": "149-ФЗ",
                        "documentDate": "2006-07-27T00:00:00",
                        "name": "Об информации, информационных технологиях и о защите информации",
                    }
                ]
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        info = await PublicationActResolver(client=client).resolve(_reference())

    assert info.found_in_registry is True
    assert info.source == "publication.pravo.gov.ru"
    assert (
        info.official_url
        == "https://publication.pravo.gov.ru/document/0001200607270014"
    )
    assert info.official_url_kind == "publication"


@pytest.mark.asyncio
async def test_resolver_returns_search_url_when_not_found() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"items": []})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        info = await PublicationActResolver(client=client).resolve(_reference())

    assert info.found_in_registry is False
    assert info.official_url_kind == "search"
    assert info.official_url.startswith("https://publication.pravo.gov.ru/search?q=")
    assert "не найдено" in (info.notes or "").casefold()


@pytest.mark.asyncio
async def test_resolver_marks_unavailable_source() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        info = await PublicationActResolver(client=client).resolve(_reference())

    assert info.found_in_registry is False
    assert "недоступен" in (info.notes or "").casefold()


@pytest.mark.asyncio
async def test_reviewer_returns_references_and_not_found_finding() -> None:
    class _FakeResolver:
        async def resolve(self, reference: NormativeReference) -> ReferenceInfo:
            return _info(False, reference)

    references, findings = await ReviewReferencesUseCase(
        ReferenceExtractor(),
        _FakeResolver(),
    ).execute(_document())

    assert len(references) == 1
    assert findings[0].type == "REFERENCE_NOT_FOUND"
    assert findings[0].severity is FindingSeverity.INFO
    assert findings[0].requires_legal_review is False


@pytest.mark.asyncio
async def test_reviewer_does_not_create_finding_for_found_reference() -> None:
    class _FakeResolver:
        async def resolve(self, reference: NormativeReference) -> ReferenceInfo:
            return _info(True, reference)

    references, findings = await ReviewReferencesUseCase(
        ReferenceExtractor(),
        _FakeResolver(),
    ).execute(_document())

    assert len(references) == 1
    assert findings == []
