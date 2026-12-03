"""add drafts

Revision ID: 004_add_drafts
Revises: 003_add_document_summary_fields
Create Date: 2026-12-03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004_add_drafts"
down_revision: Union[str, None] = "003_add_document_summary_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "drafts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("document_type", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="draft",
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("issuer", sa.String(length=512), nullable=True),
        sa.Column("prompt", sa.Text(), nullable=True),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("pdf_path", sa.String(length=1024), nullable=True),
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
    )

    op.create_index("ix_drafts_document_type", "drafts", ["document_type"])
    op.create_index("ix_drafts_status", "drafts", ["status"])
    op.create_index(
        "ix_drafts_document_type_status",
        "drafts",
        ["document_type", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_drafts_document_type_status", table_name="drafts")
    op.drop_index("ix_drafts_status", table_name="drafts")
    op.drop_index("ix_drafts_document_type", table_name="drafts")
    op.drop_table("drafts")
