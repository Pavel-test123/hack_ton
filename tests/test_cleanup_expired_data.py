from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from docflow_agent.core.config import Settings
from docflow_agent.domain.use_cases.cleanup_expired_data import (
    CleanupExpiredDataUseCase,
)


class FakeScalars:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def all(self) -> list[Any]:
        return self._items


class FakeResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalars(self) -> FakeScalars:
        return FakeScalars(self._items)

    def all(self) -> list[Any]:
        return self._items


class FakeSession:
    def __init__(self, results: list[FakeResult]) -> None:
        self._results = results
        self.calls = 0

    async def __aenter__(self) -> "FakeSession":
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def execute(self, statement: Any) -> FakeResult:
        result = self._results[self.calls]
        self.calls += 1
        return result


class FakeDatabase:
    def __init__(self, session: FakeSession) -> None:
        self._session = session

    def session(self) -> FakeSession:
        return self._session


@pytest.mark.asyncio
async def test_cleanup_deletes_old_rows_and_files(tmp_path: Path) -> None:
    pdf = tmp_path / "old.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    session = FakeSession(
        [
            FakeResult(["review-1", "review-2"]),
            FakeResult([SimpleNamespace(pdf_path=str(pdf))]),
        ]
    )
    use_case = CleanupExpiredDataUseCase(
        FakeDatabase(session),  # type: ignore[arg-type]
        Settings(
            retention_enabled=True,
            review_retention_days=30,
            draft_retention_days=30,
        ),
    )

    stats = await use_case.execute()

    assert stats.reviews_deleted == 2
    assert stats.drafts_deleted == 1
    assert stats.files_deleted == 1
    assert not pdf.exists()
    assert session.calls == 2


@pytest.mark.asyncio
async def test_cleanup_is_disabled() -> None:
    session = FakeSession([])
    use_case = CleanupExpiredDataUseCase(
        FakeDatabase(session),  # type: ignore[arg-type]
        Settings(retention_enabled=False),
    )

    stats = await use_case.execute()

    assert stats.reviews_deleted == 0
    assert session.calls == 0
