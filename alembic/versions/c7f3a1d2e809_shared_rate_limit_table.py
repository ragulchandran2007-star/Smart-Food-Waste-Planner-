"""shared_rate_limit_table

Revision ID: c7f3a1d2e809
Revises: b4c91f2a3d01
Create Date: 2026-12-14 18:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c7f3a1d2e809"
down_revision: Union[str, Sequence[str], None] = "b4c91f2a3d01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rate_limit_hits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bucket_key", sa.String(length=192), nullable=False),
        sa.Column("hit_at", sa.Float(), nullable=False),
        sa.Column("locked_until", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rate_limit_hits_bucket_key", "rate_limit_hits", ["bucket_key"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_rate_limit_hits_bucket_key", table_name="rate_limit_hits")
    op.drop_table("rate_limit_hits")
