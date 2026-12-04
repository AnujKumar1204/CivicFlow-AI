"""integrate ML classifier, agent and workforce fields

Revision ID: a1c9e2f4b7d0
Revises: 8dc00616251b
Create Date: 2026-11-28

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a1c9e2f4b7d0"
down_revision: Union[str, Sequence[str], None] = "8dc00616251b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("complaints", sa.Column("ai_category", sa.String(50), nullable=True))
    op.add_column("complaints", sa.Column("ai_category_confidence", sa.Float(), nullable=True))
    op.add_column("complaints", sa.Column("category_source", sa.String(20), nullable=True))
    op.add_column("complaints", sa.Column("duplicate_score", sa.Float(), nullable=True))

    op.add_column("incidents", sa.Column("priority_overridden", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("incidents", sa.Column("escalated", sa.Boolean(), server_default=sa.false(), nullable=False))

    op.add_column("staff_profiles", sa.Column("base_latitude", sa.Float(), nullable=True))
    op.add_column("staff_profiles", sa.Column("base_longitude", sa.Float(), nullable=True))

    op.add_column("maintenance_tasks", sa.Column("before_image_url", sa.String(500), nullable=True))
    op.add_column("maintenance_tasks", sa.Column("after_image_url", sa.String(500), nullable=True))
    op.add_column("maintenance_tasks", sa.Column("blocked_reason", sa.Text(), nullable=True))
    op.add_column("maintenance_tasks", sa.Column("rejection_count", sa.Integer(), server_default="0", nullable=False))


def downgrade() -> None:
    for table, column in [
        ("maintenance_tasks", "rejection_count"),
        ("maintenance_tasks", "blocked_reason"),
        ("maintenance_tasks", "after_image_url"),
        ("maintenance_tasks", "before_image_url"),
        ("staff_profiles", "base_longitude"),
        ("staff_profiles", "base_latitude"),
        ("incidents", "escalated"),
        ("incidents", "priority_overridden"),
        ("complaints", "duplicate_score"),
        ("complaints", "category_source"),
        ("complaints", "ai_category_confidence"),
        ("complaints", "ai_category"),
    ]:
        op.drop_column(table, column)
