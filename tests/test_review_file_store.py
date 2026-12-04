from uuid import uuid4

import pytest

from docflow_agent.infrastructure.review.review_file_store import ReviewFileStore


@pytest.mark.asyncio
async def test_review_file_store_saves_source_and_fixed(tmp_path) -> None:
    store = ReviewFileStore(tmp_path)
    review_id = uuid4()

    assert await store.read_source(review_id) is None

    source_path = await store.save_source(review_id, b"%PDF-1.4 source")
    fixed_path = await store.save_fixed(review_id, b"PK docx")

    assert source_path == tmp_path / f"{review_id}.pdf"
    assert fixed_path == tmp_path / f"{review_id}-fixed.docx"
    assert await store.read_source(review_id) == b"%PDF-1.4 source"
    assert fixed_path.read_bytes() == b"PK docx"
