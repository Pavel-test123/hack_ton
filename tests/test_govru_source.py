from datetime import date
from typing import Any

import pytest

from docflow_agent.core.config import Settings
from docflow_agent.infrastructure.parsing.govru import GovRuSource

RSS = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0">
  <channel>
    <title>Документы</title>
    <item>
      <title>Постановление Правительства РФ от 01.12.2026 № 123</title>
      <link>https://government.ru/docs/60634/</link>
      <guid>https://government.ru/docs/60634/</guid>
      <pubDate>Tue, 01 Dec 2026 10:00:00 +0300</pubDate>
      <description>О чём-то важном</description>
    </item>
  </channel>
</rss>
"""


class FakeHttp:
    async def get_text(self, url: str, **kwargs: Any) -> str:
        return RSS


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url="postgresql+asyncpg://u:p@localhost/db",
        storage_dir="data/test",
        govru_rss_url="https://government.ru/docs/rss/",
    )


async def test_list_rss(settings: Settings) -> None:
    source = GovRuSource(FakeHttp(), settings)  # type: ignore[arg-type]

    items = await source.list_rss()

    assert len(items) == 1
    assert items[0].link == "https://government.ru/docs/60634/"
    assert items[0].published_at == date(2026, 12, 1)
    assert source.external_id_for(items[0]) == "government.ru:docs/60634"
