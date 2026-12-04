"""Проверка, готов ли проект к выгрузке без пометки о доработке."""

from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.missing_field import MissingField
from ...schemas.drafts.review_flag import ReviewFlag

_BLOCKING_PATHS = frozenset(
    {
        "/title",
        "/clauses",
        "/clauses/0/text",
    }
)


class DraftReadinessChecker:
    """Определяет, нужна ли на PDF пометка «требует доработки»."""

    def is_renderable(self, document: DraftDocument) -> bool:
        return not self.blocking_fields(document)

    def blocking_fields(self, document: DraftDocument) -> list[MissingField]:
        return [
            field
            for field in document.missing_fields
            if field.blocks_review and field.path in _BLOCKING_PATHS
        ]

    def apply(self, document: DraftDocument) -> tuple[DraftDocument, bool]:
        renderable = self.is_renderable(document)
        if renderable:
            return document, True

        data = document.model_dump(mode="json")
        flags = {
            flag.get("code"): flag
            for flag in data.get("review_flags") or []
            if isinstance(flag, dict) and flag.get("code")
        }
        flags.setdefault(
            "DRAFT_REQUIRES_REVISION",
            ReviewFlag(
                code="DRAFT_REQUIRES_REVISION",
                message=(
                    "PDF сформирован как черновик: в проекте нет предмета "
                    "регулирования, содержательных пунктов или проверенного "
                    "правового основания. Документ требует доработки."
                ),
            ).model_dump(mode="json"),
        )
        data["review_flags"] = list(flags.values())
        return DraftDocument.model_validate(data), False
