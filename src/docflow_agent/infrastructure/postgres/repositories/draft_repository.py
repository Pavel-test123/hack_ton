"""Репозиторий сгенерированных проектов актов."""

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.draft import Draft


class DraftRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        draft_id: UUID | None = None,
        document_type: str,
        payload: dict[str, Any],
        prompt: str | None,
        title: str | None,
        issuer: str | None,
        status: str,
        pdf_path: str | None = None,
    ) -> Draft:
        draft = Draft(
            id=draft_id or uuid4(),
            document_type=document_type,
            payload=payload,
            prompt=prompt,
            title=title,
            issuer=issuer,
            status=status,
            version=1,
            pdf_path=pdf_path,
        )
        self._session.add(draft)
        await self._session.flush()
        await self._session.refresh(draft)
        return draft

    async def get(self, draft_id: UUID) -> Draft | None:
        stmt = select(Draft).where(Draft.id == draft_id)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        document_type: str | None = None,
        status: str | None = None,
    ) -> tuple[list[Draft], int]:
        conditions = []
        if document_type:
            conditions.append(Draft.document_type == document_type)
        if status:
            conditions.append(Draft.status == status)

        base = select(Draft)
        count_stmt = select(func.count()).select_from(Draft)
        if conditions:
            base = base.where(*conditions)
            count_stmt = count_stmt.where(*conditions)

        total = (await self._session.execute(count_stmt)).scalar_one()
        stmt = (
            base.order_by(Draft.updated_at.desc())
            .limit(limit)
            .offset(offset)
        )
        drafts = list((await self._session.execute(stmt)).scalars())
        return drafts, total

    async def update_payload(
        self,
        draft_id: UUID,
        *,
        payload: dict[str, Any],
        status: str,
        title: str | None,
        issuer: str | None,
        version: int,
        pdf_path: str | None = None,
    ) -> Draft | None:
        values: dict[str, Any] = {
            "payload": payload,
            "status": status,
            "title": title,
            "issuer": issuer,
            "version": version,
        }
        if pdf_path is not None:
            values["pdf_path"] = pdf_path
        stmt = (
            update(Draft)
            .where(Draft.id == draft_id)
            .values(**values)
            .returning(Draft)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def set_pdf_path(self, draft_id: UUID, pdf_path: str) -> Draft | None:
        stmt = (
            update(Draft)
            .where(Draft.id == draft_id)
            .values(pdf_path=pdf_path)
            .returning(Draft)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()
