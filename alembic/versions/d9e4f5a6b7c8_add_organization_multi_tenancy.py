"""add_organization_multi_tenancy

Revision ID: d9e4f5a6b7c8
Revises: c7f3a1d2e809
Create Date: 2026-12-14 19:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d9e4f5a6b7c8"
down_revision: Union[str, Sequence[str], None] = "c7f3a1d2e809"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TENANT_TABLES = [
    "users",
    "staff_invites",
    "training_jobs",
    "food_items",
    "daily_records",
    "events",
    "model_versions",
    "predictions",
    "preparation_plans",
    "manager_overrides",
    "cost_assumptions",
    "simulation_results",
    "audit_logs",
    "data_import_jobs",
]


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_organizations_slug", "organizations", ["slug"], unique=True)

    op.execute(
        "INSERT INTO organizations (id, name, slug, created_at) "
        "VALUES (1, 'Default Canteen', 'default-canteen', CURRENT_TIMESTAMP)"
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("SELECT setval(pg_get_serial_sequence('organizations', 'id'), COALESCE((SELECT MAX(id) FROM organizations), 1))")

    for tbl in TENANT_TABLES:
        op.add_column(tbl, sa.Column("organization_id", sa.Integer(), nullable=False, server_default="1"))
        op.create_index(f"ix_{tbl}_organization_id", tbl, ["organization_id"], unique=False)

    with op.batch_alter_table("food_items") as batch:
        batch.create_unique_constraint("uq_food_items_org_code", ["organization_id", "item_code"])

    with op.batch_alter_table("daily_records") as batch:
        batch.create_unique_constraint(
            "uq_daily_org_date_slot_item", ["organization_id", "service_date", "meal_slot", "item_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("daily_records") as batch:
        batch.drop_constraint("uq_daily_org_date_slot_item", type_="unique")
    with op.batch_alter_table("food_items") as batch:
        batch.drop_constraint("uq_food_items_org_code", type_="unique")
    for tbl in reversed(TENANT_TABLES):
        op.drop_index(f"ix_{tbl}_organization_id", table_name=tbl)
        op.drop_column(tbl, "organization_id")
    op.drop_index("ix_organizations_slug", table_name="organizations")
    op.drop_table("organizations")
