"""scope_food_item_and_cost_name_per_org

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-12-15 05:36:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f2a3b4c5d6e7"
down_revision: Union[str, Sequence[str], None] = "e1f2a3b4c5d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NAMING_CONVENTION = {
    "uq": "uq_%(table_name)s_%(column_0_name)s",
}


def _replace_name_unique_with_org_scoped(table_name: str, new_constraint_name: str) -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    ucs = inspector.get_unique_constraints(table_name)
    indexes = inspector.get_indexes(table_name)

    single_name_ucs = [uc["name"] for uc in ucs if uc.get("column_names") == ["name"]]
    uc_name_set = {name for name in single_name_ucs if name}
    single_name_idxs = [
        idx["name"]
        for idx in indexes
        if idx.get("unique") and idx.get("column_names") == ["name"] and idx.get("name") not in uc_name_set
    ]

    with op.batch_alter_table(table_name, naming_convention=_NAMING_CONVENTION) as batch:
        for uc_name in single_name_ucs:
            batch.drop_constraint(uc_name or f"uq_{table_name}_name", type_="unique")
        for idx_name in single_name_idxs:
            if idx_name:
                batch.drop_index(idx_name)
        batch.create_unique_constraint(new_constraint_name, ["organization_id", "name"])


def upgrade() -> None:
    _replace_name_unique_with_org_scoped("food_items", "uq_food_items_org_name")
    _replace_name_unique_with_org_scoped("cost_assumptions", "uq_cost_assumptions_org_name")


def downgrade() -> None:
    with op.batch_alter_table("cost_assumptions") as batch:
        batch.drop_constraint("uq_cost_assumptions_org_name", type_="unique")
        batch.create_unique_constraint("uq_cost_assumptions_name", ["name"])
    with op.batch_alter_table("food_items") as batch:
        batch.drop_constraint("uq_food_items_org_name", type_="unique")
        batch.create_unique_constraint("uq_food_items_name", ["name"])
