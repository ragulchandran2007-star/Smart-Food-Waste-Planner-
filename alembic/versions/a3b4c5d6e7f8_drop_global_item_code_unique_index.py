"""drop_global_item_code_unique_index

Revision ID: a3b4c5d6e7f8
Revises: f2a3b4c5d6e7
Create Date: 2026-12-15 12:45:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a3b4c5d6e7f8"
down_revision: Union[str, Sequence[str], None] = "f2a3b4c5d6e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NAMING_CONVENTION = {
    "uq": "uq_%(table_name)s_%(column_0_name)s",
}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    ucs = inspector.get_unique_constraints("food_items")
    indexes = inspector.get_indexes("food_items")

    single_code_ucs = [uc["name"] for uc in ucs if uc.get("column_names") == ["item_code"]]
    uc_name_set = {name for name in single_code_ucs if name}
    single_code_idxs = [
        idx["name"]
        for idx in indexes
        if idx.get("unique") and idx.get("column_names") == ["item_code"] and idx.get("name") not in uc_name_set
    ]
    existing_uc_names = {uc.get("name") for uc in ucs}

    with op.batch_alter_table("food_items", naming_convention=_NAMING_CONVENTION) as batch:
        for uc_name in single_code_ucs:
            batch.drop_constraint(uc_name or "uq_food_items_item_code", type_="unique")
        for idx_name in single_code_idxs:
            if idx_name:
                batch.drop_index(idx_name)
        if "uq_food_items_org_code" not in existing_uc_names:
            batch.create_unique_constraint("uq_food_items_org_code", ["organization_id", "item_code"])

    # Recreate ix_food_items_item_code as a non-unique lookup index if it was dropped
    refreshed_indexes = sa.inspect(op.get_bind()).get_indexes("food_items")
    if not any(idx.get("name") == "ix_food_items_item_code" for idx in refreshed_indexes):
        op.create_index("ix_food_items_item_code", "food_items", ["item_code"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_food_items_item_code", table_name="food_items")
    op.create_index("ix_food_items_item_code", "food_items", ["item_code"], unique=True)
