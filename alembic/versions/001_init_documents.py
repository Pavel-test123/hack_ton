"""init documents

Revision ID: 001_init_documents
Revises:
Create Date: 2026-12-03
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001_init_documents"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=False),
        sa.Column("doc_type", sa.String(length=255), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("number", sa.String(length=128), nullable=True),
        sa.Column("document_date", sa.Date(), nullable=True),
        sa.Column("publish_date", sa.Date(), nullable=True),
        sa.Column("authority", sa.String(length=512), nullable=True),
        sa.Column("region", sa.String(length=255), nullable=True),
        sa.Column("url", sa.String(length=1024), nullable=True),
        sa.Column("file_url", sa.String(length=1024), nullable=True),
        sa.Column("file_path", sa.String(length=1024), nullable=True),
        sa.Column("file_hash", sa.String(length=64), nullable=True),
        sa.Column("file_size", sa.BigInteger(), nullable=True),
        sa.Column("mime_type", sa.String(length=128), nullable=True),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("needs_ocr", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="parsed"),
        sa.Column("raw_meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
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

    op.create_index("ix_documents_source", "documents", ["source"])
    op.create_index("ix_documents_external_id", "documents", ["external_id"], unique=True)
    op.create_index("ix_documents_document_date", "documents", ["document_date"])
    op.create_index("ix_documents_publish_date", "documents", ["publish_date"])
    op.create_index("ix_documents_authority", "documents", ["authority"])
    op.create_index("ix_documents_region", "documents", ["region"])
    op.create_index("ix_documents_status", "documents", ["status"])
    op.create_index(
        "ix_documents_authority_date",
        "documents",
        ["authority", "document_date"],
    )

    # Полнотекстовый индекс для русского языка.
    op.execute(
        """
        CREATE INDEX ix_documents_fts
        ON documents
        USING gin (
            to_tsvector(
                'russian',
                coalesce(title, '') || ' ' || coalesce(text, '')
            )
        )
        """
    )


def downgrade() -> None:
    op.drop_table("documents")
