"""add document summary fields

Revision ID: 003_add_document_summary_fields
Revises: 002_add_document_analysis
Create Date: 2026-12-03
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003_add_document_summary_fields"
down_revision: Union[str, None] = "002_add_document_analysis"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("importance_type", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("short_summary", sa.Text(), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("detailed_summary", sa.Text(), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("analysis_error", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_documents_importance_type",
        "documents",
        ["importance_type"],
    )


def downgrade() -> None:
    op.drop_index("ix_documents_importance_type", table_name="documents")
    op.drop_column("documents", "analysis_error")
    op.drop_column("documents", "detailed_summary")
    op.drop_column("documents", "short_summary")
    op.drop_column("documents", "importance_type")
