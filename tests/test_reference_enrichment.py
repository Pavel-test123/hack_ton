from datetime import date

import pytest

from docflow_agent.core.exceptions.llm_error import LLMError
from docflow_agent.domain.review.reference_batch_builder import ReferenceBatchBuilder
from docflow_agent.domain.review.reference_merger import ReferenceMerger
from docflow_agent.infrastructure.llm.reference_enricher import LLMReferenceEnricher
from docflow_agent.schemas.review.act_status import ActStatus
from docflow_agent.schemas.review.normative_reference import NormativeReference
from docflow_agent.schemas.review.reference_batch import ReferenceBatch
from docflow_agent.schemas.review.reference_batch_item import ReferenceBatchItem
from docflow_agent.schemas.review.reference_enrichment import ReferenceEnrichment
from docflow_agent.schemas.review.reference_info import ReferenceInfo
from docflow_agent.schemas.review.reference_source_type import ReferenceSourceType


def _reference() -> NormativeReference:
    return NormativeReference(
        id="REF-001",
        act_type="Распоряжение",
        number="100-Р",
        date=date(2009, 4, 23),
        date_text="23 апреля 2009 года",
        title="Об образовании рабочей группы по делам казачества",
        quote="Распоряжение от 23 апреля 2009 года № 100-р",
    )


def _info() -> ReferenceInfo:
    return ReferenceInfo(
        id="REF-001",
        act_type="Распоряжение",
        number="100-Р",
        date=date(2009, 4, 23),
        date_text="23 апреля 2009 года",
        title="Об образовании рабочей группы по делам казачества",
        found_in_registry=False,
        official_url="https://publication.pravo.gov.ru/search?q=100-%D0%A0",
        official_url_kind="search",
        source="publication.pravo.gov.ru",
        quote="Распоряжение от 23 апреля 2009 года № 100-р",
    )


def test_batch_builder_builds_lookup_payload() -> None:
    batch = ReferenceBatchBuilder().build([_reference()], [_info()])

    assert len(batch.acts) == 1
    item = batch.acts[0]
    assert item.id == "REF-001"
    assert item.found is False
    assert item.official_url.startswith("https://publication.pravo.gov.ru/")
    assert item.lookup_source == "publication.pravo.gov.ru"


def test_merger_applies_status_and_actual_from_llm() -> None:
    info = _info()
    enrichment = ReferenceEnrichment(
        id=info.id,
        status=ActStatus.REPEALED,
        actual=False,
        edition="утратил силу",
        source_url=info.official_url,
        source_type=ReferenceSourceType.LLM_INFERENCE,
        confidence=0.7,
        notes="По данным правовых баз утратил силу.",
    )

    merged = ReferenceMerger().merge([info], {info.id: enrichment})[0]

    assert merged.status is ActStatus.REPEALED
    assert merged.actual is False
    assert merged.edition == "утратил силу"
    assert merged.source_type is ReferenceSourceType.LLM_INFERENCE
    assert merged.confidence == 0.7
    assert "утратил силу" in (merged.notes or "")


def test_merger_does_not_override_unknown_with_empty_status() -> None:
    info = _info().model_copy(update={"status": ActStatus.ACTIVE})
    enrichment = ReferenceEnrichment(
        id=info.id,
        status=ActStatus.UNKNOWN,
        source_type=ReferenceSourceType.NONE,
    )

    merged = ReferenceMerger().merge([info], {info.id: enrichment})[0]

    assert merged.status is ActStatus.ACTIVE


@pytest.mark.asyncio
async def test_enricher_parses_batch_response() -> None:
    class _FakeClient:
        async def complete_json(self, *, system_prompt, user_prompt):
            return {
                "acts": [
                    {
                        "id": "REF-001",
                        "status": "repealed",
                        "actual": False,
                        "edition": "утратил силу",
                        "source_url": (
                            "https://publication.pravo.gov.ru/search?q=100-%D0%A0"
                        ),
                        "source_type": "llm_inference",
                        "confidence": 0.7,
                        "notes": "По данным правовых баз утратил силу.",
                    }
                ]
            }

    batch = ReferenceBatch(
        acts=[
            ReferenceBatchItem(
                id="REF-001",
                act_type="Распоряжение",
                number="100-Р",
                date="2009-04-23",
                title="Об образовании рабочей группы",
                official_url=(
                    "https://publication.pravo.gov.ru/search?q=100-%D0%A0"
                ),
            )
        ]
    )

    result = await LLMReferenceEnricher(_FakeClient()).enrich(batch)

    assert result["REF-001"].status is ActStatus.REPEALED
    assert result["REF-001"].actual is False
    assert result["REF-001"].confidence == 0.7


@pytest.mark.asyncio
async def test_enricher_drops_invented_source_url() -> None:
    class _FakeClient:
        async def complete_json(self, *, system_prompt, user_prompt):
            return {
                "acts": [
                    {
                        "id": "REF-001",
                        "status": "active",
                        "source_url": "https://example.com/invented",
                        "source_type": "official",
                        "confidence": 0.9,
                    }
                ]
            }

    batch = ReferenceBatch(
        acts=[
            ReferenceBatchItem(
                id="REF-001",
                act_type="Закон",
                number="4979-1",
                official_url=(
                    "https://publication.pravo.gov.ru/search?q=4979-1"
                ),
            )
        ]
    )

    result = await LLMReferenceEnricher(_FakeClient()).enrich(batch)

    assert result["REF-001"].source_url is None
    assert (
        result["REF-001"].source_type
        is ReferenceSourceType.LLM_INFERENCE
    )


@pytest.mark.asyncio
async def test_enricher_falls_back_on_llm_error() -> None:
    class _FailingClient:
        async def complete_json(self, *, system_prompt, user_prompt):
            raise LLMError("LLM недоступна")

    batch = ReferenceBatch(
        acts=[
            ReferenceBatchItem(
                id="REF-001",
                act_type="Закон",
                official_url="https://publication.pravo.gov.ru/search?q=1",
            )
        ]
    )

    assert await LLMReferenceEnricher(_FailingClient()).enrich(batch) == {}
