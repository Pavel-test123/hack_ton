"""Сценарий доработки проекта акта по свободной инструкции."""

import asyncio
from uuid import UUID

from ...core.config import Settings
from ...core.exceptions.draft_not_found import DraftNotFound
from ...infrastructure.drafts.draft_generator import DraftGenerator
from ...infrastructure.drafts.pdf_renderer import DraftPdfRenderer
from ...infrastructure.drafts.template_catalog import DraftTemplateCatalog
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.models.draft import Draft
from ...infrastructure.postgres.repositories.draft_repository import DraftRepository
from ...schemas.drafts.draft_document import DraftDocument
from ..drafts.draft_validator import DraftValidator


class ReviseDraftUseCase:
    """Применяет правки LLM, повышает версию и пересобирает PDF."""

    def __init__(
        self,
        database: Database,
        settings: Settings,
        catalog: DraftTemplateCatalog,
        generator: DraftGenerator,
        validator: DraftValidator,
        renderer: DraftPdfRenderer,
    ) -> None:
        self._database = database
        self._settings = settings
        self._catalog = catalog
        self._generator = generator
        self._validator = validator
        self._renderer = renderer

    async def execute(
        self,
        draft_id: UUID,
        *,
        instruction: str,
        answers: dict[str, str] | None = None,
    ) -> Draft:
        async with self._database.session() as session:
            draft = await DraftRepository(session).get(draft_id)
        if draft is None:
            raise DraftNotFound()

        current = DraftDocument.model_validate(draft.payload)
        revised = await self._generator.revise(
            document=current,
            instruction=instruction,
            answers=answers,
        )
        profile = self._catalog.get_profile(revised.document_type)
        document = self._validator.apply(revised, profile=profile)
        status = "needs_input" if document.missing_fields else "ready"

        pdf_path = (self._settings.draft_storage_dir / f"{draft.id}.pdf").resolve()
        await asyncio.to_thread(self._renderer.render, document, pdf_path)

        async with self._database.session() as session:
            updated = await DraftRepository(session).update_payload(
                draft_id,
                payload=document.model_dump(mode="json"),
                status=status,
                title=document.title,
                issuer=document.issuer,
                version=draft.version + 1,
                pdf_path=str(pdf_path),
            )
        if updated is None:
            raise DraftNotFound()
        return updated

    async def answer(
        self,
        draft_id: UUID,
        *,
        answers: dict[str, str],
    ) -> Draft:
        return await self.execute(
            draft_id,
            instruction="Заполни поля по ответам пользователя и пересчитай missing_fields.",
            answers=answers,
        )
