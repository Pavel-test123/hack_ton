"""PostgreSQL-хранилище готовых отчётов проверки."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select

from ...schemas.review.review_report import ReviewReport
from ..postgres.database import Database
from ..postgres.models.review import Review


class ReviewStore:
    """Сохраняет отчёты в PostgreSQL и возвращает историю проверок."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def save(
        self,
        report: ReviewReport,
        *,
        created_by: str | None = None,
    ) -> None:
        metadata = report.document.metadata
        values = {
            "created_at": report.created_at,
            "status": report.status.value,
            "score": report.scores.overall,
            "counts": report.counts.model_dump(mode="json"),
            "source_file": metadata.source_file,
            "title": metadata.title,
            "issuer": metadata.issuer,
            "document_type": (
                report.document.document_type.value
                if report.document.document_type is not None
                else None
            ),
            "payload": report.model_dump(mode="json"),
        }
        async with self._database.session() as session:
            review = await session.get(Review, report.review_id)
            if review is None:
                session.add(
                    Review(
                        id=report.review_id,
                        approval_status="pending",
                        created_by=created_by,
                        **values,
                    )
                )
            else:
                for field, value in values.items():
                    setattr(review, field, value)
                if created_by and not review.created_by:
                    review.created_by = created_by
            await session.flush()

    async def get(self, review_id: UUID) -> ReviewReport | None:
        async with self._database.session() as session:
            review = await session.get(Review, review_id)
            if review is None:
                return None
            return ReviewReport.model_validate(review.payload)

    async def list(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        status: str | None = None,
        approval: str | None = None,
    ) -> tuple[list[Review], int]:
        conditions = []
        if status:
            conditions.append(Review.status == status)
        if approval:
            conditions.append(Review.approval_status == approval)

        base = select(Review)
        count_stmt = select(func.count()).select_from(Review)
        if conditions:
            base = base.where(*conditions)
            count_stmt = count_stmt.where(*conditions)

        async with self._database.session() as session:
            total = (await session.execute(count_stmt)).scalar_one()
            stmt = (
                base.order_by(Review.created_at.desc(), Review.id.desc())
                .limit(limit)
                .offset(offset)
            )
            reviews = list((await session.execute(stmt)).scalars())
        return reviews, total

    async def set_approval(
        self,
        review_id: UUID,
        *,
        status: str,
        comment: str | None,
        actor: str,
    ) -> Review | None:
        async with self._database.session() as session:
            review = await session.get(Review, review_id)
            if review is None:
                return None
            review.approval_status = status
            review.approval_comment = comment
            review.approved_by = actor
            review.approved_at = (
                datetime.now(UTC) if status != "pending" else None
            )
            await session.flush()
            await session.refresh(review)
            return review
