"""add document notes

Revision ID: 010_add_document_notes
Revises: 009_drop_users
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "010_add_document_notes"
down_revision: str | None = "009_drop_users"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_notes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("author", sa.String(length=255), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=True),
        sa.Column("start_offset", sa.Integer(), nullable=True),
        sa.Column("end_offset", sa.Integer(), nullable=True),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="open",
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
            ["document_id"],
            ["documents.id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_document_notes_document_id",
        "document_notes",
        ["document_id"],
    )
    op.create_index(
        "ix_document_notes_status",
        "document_notes",
        ["status"],
    )
    op.create_index(
        "ix_document_notes_created_at",
        "document_notes",
        ["created_at"],
    )
    op.create_index(
        "ix_document_notes_document_created_at",
        "document_notes",
        ["document_id", "created_at"],
    )
    op.create_index(
        "ix_document_notes_document_status",
        "document_notes",
        ["document_id", "status"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_document_notes_document_status",
        table_name="document_notes",
    )
    op.drop_index(
        "ix_document_notes_document_created_at",
        table_name="document_notes",
    )
    op.drop_index("ix_document_notes_created_at", table_name="document_notes")
    op.drop_index("ix_document_notes_status", table_name="document_notes")
    op.drop_index("ix_document_notes_document_id", table_name="document_notes")
    op.drop_table("document_notes")
