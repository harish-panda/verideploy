"""Track the evidence snapshot used by each release decision."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_evidence_revision"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("releases") as batch_op:
        batch_op.add_column(
            sa.Column("evidence_revision", sa.Integer(), nullable=False, server_default="0")
        )
    with op.batch_alter_table("decisions") as batch_op:
        batch_op.add_column(
            sa.Column("evidence_revision", sa.Integer(), nullable=False, server_default="0")
        )


def downgrade() -> None:
    with op.batch_alter_table("decisions") as batch_op:
        batch_op.drop_column("evidence_revision")
    with op.batch_alter_table("releases") as batch_op:
        batch_op.drop_column("evidence_revision")
