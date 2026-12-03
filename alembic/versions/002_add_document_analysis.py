"""add document analysis

Revision ID: 002_add_document_analysis
Revises: 001_init_documents
Create Date: 2026-12-03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002_add_document_analysis"
down_revision: Union[str, None] = "001_init_documents"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("importance", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("importance_score", sa.SmallInteger(), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("importance_reason", sa.String(length=1024), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("summary", sa.Text(), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column(
            "analysis_status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
        ),
    )
    op.add_column(
        "documents",
        sa.Column("analysis_method", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_index("ix_documents_importance", "documents", ["importance"])
    op.create_index(
        "ix_documents_analysis_status",
        "documents",
        ["analysis_status"],
    )


def downgrade() -> None:
    op.drop_index("ix_documents_analysis_status", table_name="documents")
    op.drop_index("ix_documents_importance", table_name="documents")
    op.drop_column("documents", "analyzed_at")
    op.drop_column("documents", "analysis_method")
    op.drop_column("documents", "analysis_status")
    op.drop_column("documents", "summary")
    op.drop_column("documents", "importance_reason")
    op.drop_column("documents", "importance_score")
    op.drop_column("documents", "importance")
