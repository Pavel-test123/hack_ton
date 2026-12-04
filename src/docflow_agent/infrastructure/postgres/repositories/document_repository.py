"""Репозиторий документов."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import func, literal_column, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ....domain.analysis.document_analysis import DocumentAnalysis
from ...parsing.models import ParsedDocument
from ...storage.stored_file import StoredFile
from ..models.document import Document


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def exists(self, external_id: str) -> bool:
        stmt = select(Document.id).where(Document.external_id == external_id).limit(1)
        return (await self._session.execute(stmt)).scalar_one_or_none() is not None

    async def get_by_external_id(self, external_id: str) -> Document | None:
        stmt = select(Document).where(Document.external_id == external_id)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def upsert(
        self,
        parsed: ParsedDocument,
        stored: StoredFile | None = None,
    ) -> tuple[Document, bool]:
        """Вставляет или обновляет документ. Возвращает (документ, создан_ли)."""
        existed = await self.exists(parsed.external_id)
        now = datetime.now(UTC)

        values = {
            "source": parsed.source,
            "external_id": parsed.external_id,
            "doc_type": parsed.doc_type,
            "title": parsed.title,
            "number": parsed.number,
            "document_date": parsed.document_date,
            "publish_date": parsed.publish_date,
            "authority": parsed.authority,
            "region": parsed.region,
            "url": parsed.url,
            "file_url": parsed.file_url,
            "file_path": stored.path if stored else None,
            "file_hash": stored.sha256 if stored else None,
            "file_size": stored.size if stored else None,
            "mime_type": parsed.mime_type,
            "text": parsed.text,
            "needs_ocr": parsed.needs_ocr,
            "status": "parsed" if not parsed.needs_ocr else "needs_ocr",
            "raw_meta": parsed.raw_meta,
            "updated_at": now,
        }

        stmt = (
            pg_insert(Document)
            .values(**values)
            .on_conflict_do_update(
                index_elements=[Document.external_id],
                set_={key: value for key, value in values.items() if key != "external_id"},
            )
            .returning(Document)
        )
        document = (await self._session.execute(stmt)).scalar_one()
        return document, not existed

    async def save_analysis(
        self,
        document_id: UUID,
        analysis: DocumentAnalysis,
    ) -> Document | None:
        """Сохраняет важность, сводки и служебные поля анализа."""
        stmt = (
            update(Document)
            .where(Document.id == document_id)
            .values(
                importance=analysis.importance.value,
                importance_score=analysis.importance_score,
                importance_type=analysis.importance_type.value,
                importance_reason=analysis.importance_reason[:1024],
                summary=analysis.short_summary or analysis.summary,
                short_summary=analysis.short_summary or analysis.summary,
                detailed_summary=analysis.detailed_summary or analysis.summary,
                analysis_status="done",
                analysis_method=analysis.method,
                analysis_error=None,
                analyzed_at=datetime.now(UTC),
            )
            .returning(Document)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_pending_analysis(self, *, limit: int = 100) -> list[Document]:
        stmt = (
            select(Document)
            .where(Document.analysis_status.in_(("pending", "failed")))
            .order_by(Document.created_at.asc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars())

    async def mark_analysis_failed(self, document_id: UUID, error: str = "") -> None:
        stmt = (
            update(Document)
            .where(Document.id == document_id)
            .values(
                analysis_status="failed",
                analysis_error=error[:2000] if error else None,
                analyzed_at=datetime.now(UTC),
            )
        )
        await self._session.execute(stmt)

    async def list(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        source: str | None = None,
        region: str | None = None,
        importance: str | None = None,
        importance_type: str | None = None,
        query: str | None = None,
        authority: str | None = None,
        analysis_status: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> tuple[list[Document], int]:
        conditions = []
        if source:
            conditions.append(Document.source == source)
        if region:
            conditions.append(Document.region == region)
        if importance:
            conditions.append(Document.importance == importance)
        if importance_type:
            conditions.append(Document.importance_type == importance_type)
        if authority:
            conditions.append(Document.authority.ilike(f"%{authority.strip()}%"))
        if analysis_status:
            conditions.append(Document.analysis_status == analysis_status)
        if date_from is not None:
            conditions.append(Document.publish_date >= date_from)
        if date_to is not None:
            conditions.append(Document.publish_date <= date_to)
        if query and query.strip():
            pattern = f"%{query.strip()}%"
            conditions.append(
                or_(
                    Document.title.ilike(pattern),
                    Document.number.ilike(pattern),
                    Document.authority.ilike(pattern),
                    Document.short_summary.ilike(pattern),
                    Document.detailed_summary.ilike(pattern),
                )
            )

        base = select(Document)
        count_stmt = select(func.count()).select_from(Document)
        if conditions:
            base = base.where(*conditions)
            count_stmt = count_stmt.where(*conditions)

        total = (await self._session.execute(count_stmt)).scalar_one()
        stmt = base.order_by(Document.publish_date.desc().nulls_last(), Document.created_at.desc())
        stmt = stmt.limit(limit).offset(offset)
        documents = list((await self._session.execute(stmt)).scalars())
        return documents, total

    async def update_text(self, document_id: UUID, text: str) -> Document | None:
        stmt = (
            update(Document)
            .where(Document.id == document_id)
            .values(
                text=text,
                needs_ocr=False,
                status="parsed",
                analysis_status="pending",
                analysis_error=None,
                updated_at=datetime.now(UTC),
            )
            .returning(Document)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_for_analysis(
        self,
        *,
        limit: int = 100,
        force: bool = False,
    ) -> list[Document]:
        stmt = select(Document)
        if not force:
            stmt = stmt.where(Document.analysis_status.in_(("pending", "failed")))
        stmt = stmt.order_by(Document.created_at.asc()).limit(limit)
        return list((await self._session.execute(stmt)).scalars())

    async def statistics(self) -> dict[str, int]:
        total = await self.count()
        importance = await self.importance_counts()
        with_text_stmt = select(func.count()).select_from(Document).where(
            Document.needs_ocr.is_(False)
        )
        analyzed_stmt = (
            select(func.count())
            .select_from(Document)
            .where(Document.analysis_status == "done")
        )
        with_text = (await self._session.execute(with_text_stmt)).scalar_one()
        analyzed = (await self._session.execute(analyzed_stmt)).scalar_one()
        return {
            "total": total,
            "critical": importance.get("critical", 0),
            "important": importance.get("important", 0),
            "informational": importance.get("informational", 0),
            "pending": importance.get("pending", 0),
            "with_text": with_text,
            "analyzed": analyzed,
        }

    async def get(self, document_id: UUID) -> Document | None:
        stmt = select(Document).where(Document.id == document_id)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def find_by_number(
        self,
        number: str,
        *,
        document_date: date | None = None,
        limit: int = 10,
    ) -> list[Document]:
        """Ищет акт по номеру; цифры используются как широкий фильтр."""
        normalized = number.casefold().replace("№", "").strip()
        digits = "".join(char for char in normalized if char.isdigit())
        pattern = f"%{digits}%" if digits else f"%{normalized}%"
        stmt = select(Document).where(
            Document.number.is_not(None),
            Document.number.ilike(pattern),
        )
        if document_date is not None:
            stmt = stmt.where(
                or_(
                    Document.document_date == document_date,
                    Document.publish_date == document_date,
                )
            )
        stmt = stmt.limit(limit)
        return list((await self._session.execute(stmt)).scalars())

    async def search(self, query: str, *, limit: int = 20) -> list[Document]:
        query = (query or "").strip()
        if not query:
            return []

        tsv = func.to_tsvector(
            literal_column("'russian'"),
            func.coalesce(Document.title, "") + " " + func.coalesce(Document.text, ""),
        )
        tsq = func.plainto_tsquery(literal_column("'russian'"), query)
        stmt = (
            select(Document)
            .where(tsv.op("@@")(tsq))
            .order_by(func.ts_rank(tsv, tsq).desc(), Document.publish_date.desc().nulls_last())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars())

    async def count(self) -> int:
        stmt = select(func.count()).select_from(Document)
        return (await self._session.execute(stmt)).scalar_one()

    async def importance_counts(self) -> dict[str, int]:
        stmt = select(Document.importance, func.count()).group_by(Document.importance)
        rows = (await self._session.execute(stmt)).all()
        return {(importance or "pending"): count for importance, count in rows}
