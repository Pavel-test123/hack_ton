"""Сценарий подготовки пресс-релиза по готовому проекту акта."""

from uuid import UUID

from ...core.exceptions.draft_not_found import DraftNotFound
from ...infrastructure.drafts.press_release_generator import PressReleaseGenerator
from ...infrastructure.postgres.database import Database
from ...infrastructure.postgres.models.press_release import DraftPressRelease
from ...infrastructure.postgres.repositories.draft_repository import DraftRepository
from ...infrastructure.postgres.repositories.press_release_repository import (
    PressReleaseRepository,
)
from ...schemas.drafts.draft_document import DraftDocument
from ...schemas.drafts.press_release_tone import PressReleaseTone


class GeneratePressReleaseUseCase:
    """Собирает релиз из черновика и сохраняет его отдельной записью."""

    def __init__(
        self,
        database: Database,
        generator: PressReleaseGenerator,
    ) -> None:
        self._database = database
        self._generator = generator

    async def execute(
        self,
        draft_id: UUID,
        *,
        tone: PressReleaseTone,
        instruction: str | None = None,
    ) -> tuple[DraftPressRelease, int]:
        async with self._database.session() as session:
            draft = await DraftRepository(session).get(draft_id)
        if draft is None:
            raise DraftNotFound()

        document = DraftDocument.model_validate(draft.payload)
        release = await self._generator.generate(
            document=document,
            tone=tone,
            instruction=instruction,
        )

        async with self._database.session() as session:
            saved = await PressReleaseRepository(session).upsert(
                draft_id=draft.id,
                tone=tone.value,
                payload=release.model_dump(mode="json"),
                source_draft_version=draft.version,
            )
        return saved, draft.version
