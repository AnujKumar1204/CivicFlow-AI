
"""add AI priority prediction fields

Revision ID: 8dc00616251b
Revises: 7619d46715c2
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8dc00616251b"
down_revision: Union[str, Sequence[str], None] = "7619d46715c2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "incidents",
        sa.Column(
            "ai_predicted_priority",
            sa.String(length=20),
            nullable=True,
        ),
    )

    op.add_column(
        "incidents",
        sa.Column(
            "ai_priority_reason",
            sa.Text(),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("incidents", "ai_priority_reason")
    op.drop_column("incidents", "ai_predicted_priority")
