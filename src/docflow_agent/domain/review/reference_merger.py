"""Слияние ответа LLM с результатами внешнего lookup."""

from ...schemas.review.act_status import ActStatus
from ...schemas.review.reference_enrichment import ReferenceEnrichment
from ...schemas.review.reference_info import ReferenceInfo
from ...schemas.review.reference_source_type import ReferenceSourceType


class ReferenceMerger:
    """Переносит статус и актуальность из ответа LLM в ReferenceInfo."""

    def merge(
        self,
        infos: list[ReferenceInfo],
        enrichments: dict[str, ReferenceEnrichment],
    ) -> list[ReferenceInfo]:
        merged: list[ReferenceInfo] = []
        for info in infos:
            enrichment = enrichments.get(info.id)
            if enrichment is None:
                merged.append(info)
                continue
            source_type = enrichment.source_type
            if (
                enrichment.status is not ActStatus.UNKNOWN
                and source_type is ReferenceSourceType.NONE
            ):
                source_type = ReferenceSourceType.LLM_INFERENCE
            notes = " ".join(
                part
                for part in (info.notes, enrichment.notes)
                if part
            ).strip()
            merged.append(
                info.model_copy(
                    update={
                        "status": (
                            enrichment.status
                            if enrichment.status is not ActStatus.UNKNOWN
                            else info.status
                        ),
                        "actual": enrichment.actual,
                        "edition": enrichment.edition or info.edition,
                        "source_type": source_type,
                        "confidence": enrichment.confidence,
                        "notes": notes or None,
                    }
                )
            )
        return merged
