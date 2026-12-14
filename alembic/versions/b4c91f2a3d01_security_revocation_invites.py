"""security_revocation_invites

Revision ID: b4c91f2a3d01
Revises: 9827535fa0b3
Create Date: 2026-12-14 18:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b4c91f2a3d01"
down_revision: Union[str, Sequence[str], None] = "9827535fa0b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("token_valid_after", sa.DateTime(), nullable=True))
    op.add_column("users", sa.Column("otp_verified_at", sa.DateTime(), nullable=True))

    op.create_table(
        "revoked_tokens",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("jti", sa.String(length=128), nullable=False),
        sa.Column("token_type", sa.String(length=16), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"], unique=True)

    op.create_table(
        "staff_invites",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("email", sa.String(length=160), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("invited_by", sa.String(length=160), nullable=False),
        sa.Column("used", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_staff_invites_email", "staff_invites", ["email"], unique=False)
    op.create_index("ix_staff_invites_token_hash", "staff_invites", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_staff_invites_token_hash", table_name="staff_invites")
    op.drop_index("ix_staff_invites_email", table_name="staff_invites")
    op.drop_table("staff_invites")
    op.drop_index("ix_revoked_tokens_jti", table_name="revoked_tokens")
    op.drop_table("revoked_tokens")
    op.drop_column("users", "otp_verified_at")
    op.drop_column("users", "token_valid_after")
