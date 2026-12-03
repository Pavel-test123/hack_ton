"""LLM-обогащение batch-ссылок статусом и актуальностью."""

from pydantic import ValidationError

from ...core.config import get_settings
from ...core.exceptions.llm_error import LLMError
from ...schemas.review.reference_batch import ReferenceBatch
from ...schemas.review.reference_enrichment import ReferenceEnrichment
from ...schemas.review.reference_enrichment_batch import ReferenceEnrichmentBatch
from ...schemas.review.reference_source_type import ReferenceSourceType
from .client import LLMClient
from .prompts.reference_enrichment import (
    REFERENCE_ENRICHMENT_SYSTEM_PROMPT,
    build_reference_enrichment_prompt,
)


class LLMReferenceEnricher:
    """Просит LLM вернуть статус и актуальность по batch."""

    def __init__(self, client: LLMClient | None = None) -> None:
        self._client = client

    async def enrich(
        self,
        batch: ReferenceBatch,
    ) -> dict[str, ReferenceEnrichment]:
        if not batch.acts:
            return {}
        client = self._client or LLMClient(get_settings())
        owns_client = self._client is None
        try:
            raw = await client.complete_json(
                system_prompt=REFERENCE_ENRICHMENT_SYSTEM_PROMPT,
                user_prompt=build_reference_enrichment_prompt(batch),
            )
            parsed = ReferenceEnrichmentBatch.model_validate(raw)
        except (LLMError, ValidationError):
            return {}
        finally:
            if owns_client:
                await client.close()

        allowed_urls = {item.official_url for item in batch.acts}
        result: dict[str, ReferenceEnrichment] = {}
        for enrichment in parsed.acts:
            if (
                enrichment.source_url
                and enrichment.source_url not in allowed_urls
            ):
                enrichment = enrichment.model_copy(
                    update={
                        "source_url": None,
                        "source_type": ReferenceSourceType.LLM_INFERENCE,
                    }
                )
            if (
                enrichment.source_type is ReferenceSourceType.LLM_INFERENCE
                and enrichment.confidence > 0.7
            ):
                enrichment = enrichment.model_copy(
                    update={"confidence": 0.7}
                )
            result[enrichment.id] = enrichment
        return result
