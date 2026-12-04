"""Репозиторий пресс-релизов по проектам актов."""

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.press_release import DraftPressRelease


class PressReleaseRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, draft_id: UUID, tone: str) -> DraftPressRelease | None:
        stmt = select(DraftPressRelease).where(
            DraftPressRelease.draft_id == draft_id,
            DraftPressRelease.tone == tone,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_by_draft(self, draft_id: UUID) -> list[DraftPressRelease]:
        stmt = (
            select(DraftPressRelease)
            .where(DraftPressRelease.draft_id == draft_id)
            .order_by(DraftPressRelease.tone)
        )
        return list((await self._session.execute(stmt)).scalars())

    async def upsert(
        self,
        *,
        draft_id: UUID,
        tone: str,
        payload: dict[str, Any],
        source_draft_version: int,
    ) -> DraftPressRelease:
        stmt = (
            insert(DraftPressRelease)
            .values(
                id=uuid4(),
                draft_id=draft_id,
                tone=tone,
                payload=payload,
                source_draft_version=source_draft_version,
            )
            .on_conflict_do_update(
                constraint="uq_draft_press_releases_draft_tone",
                set_={
                    "payload": payload,
                    "source_draft_version": source_draft_version,
                    "updated_at": func.now(),
                },
            )
            .returning(DraftPressRelease)
        )
        return (await self._session.execute(stmt)).scalar_one()
