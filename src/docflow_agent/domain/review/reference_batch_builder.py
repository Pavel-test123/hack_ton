"""Сборка batch-запроса по ссылкам."""

from ...schemas.review.normative_reference import NormativeReference
from ...schemas.review.reference_batch import ReferenceBatch
from ...schemas.review.reference_batch_item import ReferenceBatchItem
from ...schemas.review.reference_info import ReferenceInfo


class ReferenceBatchBuilder:
    """Объединяет ссылки и результаты lookup в один batch."""

    def build(
        self,
        references: list[NormativeReference],
        infos: list[ReferenceInfo],
    ) -> ReferenceBatch:
        by_id = {info.id: info for info in infos}
        acts: list[ReferenceBatchItem] = []
        for reference in references:
            info = by_id.get(reference.id)
            if info is None:
                continue
            acts.append(
                ReferenceBatchItem(
                    id=reference.id,
                    act_type=info.act_type,
                    number=info.number or reference.number,
                    date=info.date.isoformat() if info.date else None,
                    date_text=info.date_text,
                    title=info.title or reference.title,
                    lookup_source=info.source,
                    found=info.found_in_registry,
                    official_url=info.official_url,
                    lookup_notes=info.notes,
                )
            )
        return ReferenceBatch(acts=acts)
