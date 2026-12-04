"""Репозиторий заметок к распознанным документам."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.document_note import DocumentNoteRecord


class DocumentNoteRepository:
    """CRUD заметок без привязки к конкретному UI."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(
        self,
        document_id: UUID,
        *,
        status: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> tuple[list[DocumentNoteRecord], int]:
        conditions = [DocumentNoteRecord.document_id == document_id]
        if status is not None:
            conditions.append(DocumentNoteRecord.status == status)

        count_stmt = (
            select(func.count())
            .select_from(DocumentNoteRecord)
            .where(*conditions)
        )
        stmt = (
            select(DocumentNoteRecord)
            .where(*conditions)
            .order_by(
                DocumentNoteRecord.created_at.asc(),
                DocumentNoteRecord.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        total = (await self._session.execute(count_stmt)).scalar_one()
        items = list((await self._session.execute(stmt)).scalars())
        return items, total

    async def get(
        self,
        document_id: UUID,
        note_id: UUID,
    ) -> DocumentNoteRecord | None:
        stmt = select(DocumentNoteRecord).where(
            DocumentNoteRecord.id == note_id,
            DocumentNoteRecord.document_id == document_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def create(
        self,
        *,
        document_id: UUID,
        author: str,
        text: str,
        quote: str | None,
        start_offset: int | None,
        end_offset: int | None,
        page: int | None,
    ) -> DocumentNoteRecord:
        note = DocumentNoteRecord(
            document_id=document_id,
            author=author,
            text=text,
            quote=quote,
            start_offset=start_offset,
            end_offset=end_offset,
            page=page,
            status="open",
        )
        self._session.add(note)
        await self._session.flush()
        await self._session.refresh(note)
        return note

    async def update(
        self,
        document_id: UUID,
        note_id: UUID,
        *,
        text: str | None = None,
        status: str | None = None,
    ) -> DocumentNoteRecord | None:
        values: dict[str, object] = {"updated_at": datetime.now(UTC)}
        if text is not None:
            values["text"] = text
        if status is not None:
            values["status"] = status

        stmt = (
            update(DocumentNoteRecord)
            .where(
                DocumentNoteRecord.id == note_id,
                DocumentNoteRecord.document_id == document_id,
            )
            .values(**values)
            .returning(DocumentNoteRecord)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def delete(self, document_id: UUID, note_id: UUID) -> bool:
        stmt = (
            delete(DocumentNoteRecord)
            .where(
                DocumentNoteRecord.id == note_id,
                DocumentNoteRecord.document_id == document_id,
            )
            .returning(DocumentNoteRecord.id)
        )
        deleted = (await self._session.execute(stmt)).scalar_one_or_none()
        return deleted is not None
