"""Add artifact binding and producer metadata to evidence."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_supply_chain_evidence"
down_revision: str | None = "0004_background_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("evidence") as batch_op:
        batch_op.add_column(sa.Column("subject_digest", sa.String(100), nullable=True))
        batch_op.add_column(sa.Column("report_format", sa.String(80), nullable=True))
        batch_op.add_column(sa.Column("schema_version", sa.String(40), nullable=True))
        batch_op.add_column(sa.Column("tool_version", sa.String(80), nullable=True))
        batch_op.add_column(
            sa.Column(
                "integrity_verified",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("evidence") as batch_op:
        batch_op.drop_column("integrity_verified")
        batch_op.drop_column("tool_version")
        batch_op.drop_column("schema_version")
        batch_op.drop_column("report_format")
        batch_op.drop_column("subject_digest")
