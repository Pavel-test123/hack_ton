"""add draft press releases

Revision ID: 008_add_draft_press_releases
Revises: 007_add_review_workflow
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "008_add_draft_press_releases"
down_revision: str | None = "007_add_review_workflow"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "draft_press_releases",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "draft_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("tone", sa.String(length=32), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "source_draft_version",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["draft_id"],
            ["drafts.id"],
            name="fk_draft_press_releases_draft_id",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "draft_id",
            "tone",
            name="uq_draft_press_releases_draft_tone",
        ),
    )
    op.create_index(
        "ix_draft_press_releases_draft_id",
        "draft_press_releases",
        ["draft_id"],
    )
    op.create_index(
        "ix_draft_press_releases_draft_tone",
        "draft_press_releases",
        ["draft_id", "tone"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_draft_press_releases_draft_tone",
        table_name="draft_press_releases",
    )
    op.drop_index(
        "ix_draft_press_releases_draft_id",
        table_name="draft_press_releases",
    )
    op.drop_table("draft_press_releases")
