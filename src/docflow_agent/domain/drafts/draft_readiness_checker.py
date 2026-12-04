"""Проверка, готов ли проект к выгрузке в PDF."""

from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.missing_field import MissingField
from ...schemas.drafts.review_flag import ReviewFlag

_BLOCKING_PATHS = frozenset(
    {
        "/title",
        "/clauses",
        "/clauses/0/text",
        "/legal_bases",
    }
)


class DraftReadinessChecker:
    """Не даёт выпустить PDF без содержательной части и основания."""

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
            "DOCUMENT_NOT_RENDERABLE",
            ReviewFlag(
                code="DOCUMENT_NOT_RENDERABLE",
                message=(
                    "PDF не сформирован: в проекте нет предмета регулирования, "
                    "содержательных пунктов или проверенного правового основания."
                ),
            ).model_dump(mode="json"),
        )
        data["review_flags"] = list(flags.values())
        return DraftDocument.model_validate(data), False
