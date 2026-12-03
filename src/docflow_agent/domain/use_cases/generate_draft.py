"""Сценарий создания проекта акта."""

import asyncio
from uuid import uuid4

from ...core.config import Settings
from ...infrastructure.drafts.draft_generator import DraftGenerator
from ...infrastructure.drafts.pdf_renderer import DraftPdfRenderer
from ...infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.models.draft import Draft
from ...infrastructure.postgres.repositories.draft_repository import DraftRepository
from ...schemas.drafts.draft_create_request import DraftCreateRequest
from ..drafts.draft_validator import DraftValidator
from ..drafts.legal_basis_validator import LegalBasisValidator
from ..drafts.legal_context_resolver import LegalContextResolver


class GenerateDraftUseCase:
    """Генерирует JSON, проверяет его и сразу собирает PDF."""

    def __init__(
        self,
        database: Database,
        settings: Settings,
        catalog: DraftTemplateCatalog,
        generator: DraftGenerator,
        validator: DraftValidator,
        renderer: DraftPdfRenderer,
        legal_resolver: LegalContextResolver | None = None,
        legal_validator: LegalBasisValidator | None = None,
    ) -> None:
        self._database = database
        self._settings = settings
        self._catalog = catalog
        self._generator = generator
        self._validator = validator
        self._renderer = renderer
        self._legal_resolver = legal_resolver
        self._legal_validator = legal_validator

    async def execute(
        self,
        request: DraftCreateRequest,
        *,
        answers: dict[str, str] | None = None,
    ) -> Draft:
        profile = self._catalog.get_profile(request.document_type)
        legal_context = None
        if self._legal_resolver is not None:
            legal_context = await self._legal_resolver.resolve_for_create(
                request,
                answers=answers,
            )
        raw_document = await self._generator.generate(
            request,
            answers=answers,
            legal_context=legal_context,
        )
        document = self._validator.apply(
            raw_document,
            profile=profile,
            request=request,
        )
        if self._legal_validator is not None and legal_context is not None:
            document = self._legal_validator.apply(document, legal_context)
        status = "needs_input" if document.missing_fields else "ready"

        draft_id = uuid4()
        pdf_path = (self._settings.draft_storage_dir / f"{draft_id}.pdf").resolve()
        await asyncio.to_thread(self._renderer.render, document, pdf_path)

        async with self._database.session() as session:
            return await DraftRepository(session).create(
                draft_id=draft_id,
                document_type=document.document_type.value,
                payload=document.model_dump(mode="json"),
                prompt=request.prompt,
                title=document.title,
                issuer=document.issuer,
                status=status,
                pdf_path=str(pdf_path),
            )
