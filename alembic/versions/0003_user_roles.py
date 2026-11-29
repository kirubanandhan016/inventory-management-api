"""Add constrained user roles for catalog and inventory authorization."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_user_roles"
down_revision: Union[str, None] = "0002_order_inventory_checks"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column(
                "role",
                sa.String(length=20),
                server_default="customer",
                nullable=False,
            )
        )
        batch_op.create_check_constraint(
            "ck_users_role_valid",
            "role IN ('admin', 'staff', 'customer')",
        )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("ck_users_role_valid", type_="check")
        batch_op.drop_column("role")
