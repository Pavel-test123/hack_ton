"""Сборка правового контекста перед генерацией проекта."""

from ...infrastructure.drafts.legal_reference_extractor import (
    LegalReferenceExtractor,
)
from ...infrastructure.drafts.legal_registry import LegalRegistry
from ...schemas.drafts.draft_create_request import DraftCreateRequest
from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.legal_context import LegalContext


class LegalContextResolver:
    """Извлекает ссылки и проверяет их по реестру."""

    def __init__(
        self,
        extractor: LegalReferenceExtractor,
        registry: LegalRegistry,
    ) -> None:
        self._extractor = extractor
        self._registry = registry

    async def resolve_for_create(
        self,
        request: DraftCreateRequest,
        *,
        answers: dict[str, str] | None = None,
    ) -> LegalContext:
        extraction = await self._extractor.extract(request, answers=answers)
        context = await self._registry.resolve(extraction)
        return await self._registry.attach_documents(
            context,
            request.basis_document_ids,
        )

    async def resolve_for_revision(
        self,
        document: DraftDocument,
        instruction: str,
        *,
        answers: dict[str, str] | None = None,
    ) -> LegalContext:
        extraction = await self._extractor.extract_for_revision(
            document,
            instruction,
            answers=answers,
        )
        return await self._registry.resolve(extraction)
