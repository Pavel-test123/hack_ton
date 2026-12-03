from datetime import date
from typing import Any

import pytest

from docflow_agent.core.config import Settings
from docflow_agent.infrastructure.parsing.pravo import PravoSource, clean_text, parse_date


class FakeHttp:
    def __init__(self, json_responses: list[Any]) -> None:
        self.json_responses = json_responses
        self.calls: list[tuple[str, dict | None]] = []

    async def get_json(self, url: str, **kwargs: Any) -> Any:
        self.calls.append((url, kwargs.get("params")))
        return self.json_responses.pop(0)

    async def get_bytes(self, url: str, **kwargs: Any) -> bytes:
        raise AssertionError("PDF не должен скачиваться в этом тесте")


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        storage_dir="data/test",
        pravo_blocks="region39,government",
        pravo_region_name="Калининградская область",
        sync_max_pages=5,
    )


async def test_list_by_date_uses_dd_mm_yyyy(settings: Settings) -> None:
    http = FakeHttp(
        [
            {
                "items": [{"eoNumber": "3901202612030009", "number": "46-НПА"}],
                "pagesTotalCount": 1,
            }
        ]
    )
    source = PravoSource(http, settings)  # type: ignore[arg-type]

    items = await source.list_by_date("region39", date(2026, 12, 3))

    assert len(items) == 1
    assert items[0].eo_number == "3901202612030009"
    assert http.calls[0][1] == {
        "Block": "region39",
        "PeriodType": "day",
        "Date": "03.12.2026",
        "PageSize": 200,
        "Index": 1,
    }


async def test_fetch_document_maps_metadata(settings: Settings) -> None:
    detail = {
        "documentType": {"name": "Приказ"},
        "signatoryAuthorities": [
            {"isMain": True, "name": "Министерство социальной политики Калининградской области"}
        ],
        "eoNumber": "3901202612030009",
        "name": 'О внесении изменений в приказ <br /> "О чём-то"',
        "number": "46-НПА",
        "documentDate": "2026-11-27T00:00:00",
        "publishDateShort": "2026-12-03T00:00:00",
        "pagesCount": 4,
    }
    http = FakeHttp([detail])
    source = PravoSource(http, settings)  # type: ignore[arg-type]
    item = type("Item", (), {"eo_number": "3901202612030009", "block": "region39", "raw": {}})()

    document, payload = await source.fetch_document(item, download_pdf=False)  # type: ignore[arg-type]

    assert payload is None
    assert document.external_id == "3901202612030009"
    assert document.doc_type == "Приказ"
    assert document.number == "46-НПА"
    assert document.region == "Калининградская область"
    assert document.document_date == date(2026, 11, 27)
    assert document.publish_date == date(2026, 12, 3)
    assert document.needs_ocr is True
    assert "<br" not in document.title


def test_clean_text_and_parse_date() -> None:
    assert clean_text("Первая<br />Вторая") == "Первая\nВторая"
    assert parse_date("03.12.2026") == date(2026, 12, 3)
    assert parse_date("2026-12-03T00:00:00") == date(2026, 12, 3)
    assert parse_date(None) is None
