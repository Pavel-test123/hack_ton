"""Batch-ответ LLM по ссылкам."""

from pydantic import BaseModel, Field

from .reference_enrichment import ReferenceEnrichment


class ReferenceEnrichmentBatch(BaseModel):
    """Контейнер ответа LLM."""

    acts: list[ReferenceEnrichment] = Field(default_factory=list)
