"""add review workflow

Revision ID: 007_add_review_workflow
Revises: 006_add_users
Create Date: 2026-12-04
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "007_add_review_workflow"
down_revision: Union[str, None] = "006_add_users"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "reviews",
        sa.Column(
            "approval_status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
        ),
    )
    op.add_column("reviews", sa.Column("approval_comment", sa.Text(), nullable=True))
    op.add_column(
        "reviews",
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "reviews",
        sa.Column("approved_by", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "reviews",
        sa.Column("created_by", sa.String(length=255), nullable=True),
    )
    op.create_index(
        "ix_reviews_approval_status",
        "reviews",
        ["approval_status"],
    )
    op.create_index(
        "ix_reviews_approval_status_created_at",
        "reviews",
        ["approval_status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_reviews_approval_status_created_at", table_name="reviews")
    op.drop_index("ix_reviews_approval_status", table_name="reviews")
    op.drop_column("reviews", "created_by")
    op.drop_column("reviews", "approved_by")
    op.drop_column("reviews", "approved_at")
    op.drop_column("reviews", "approval_comment")
    op.drop_column("reviews", "approval_status")
