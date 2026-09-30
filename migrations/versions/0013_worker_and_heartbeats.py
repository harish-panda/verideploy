"""Add process heartbeats and a queue index for the separate worker (ADR 0029)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_worker_and_heartbeats"
down_revision: str | None = "0012_audit_chain_and_retention"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "process_heartbeats",
        sa.Column("id", sa.String(200), primary_key=True),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("hostname", sa.String(255), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("jobs_processed", sa.Integer(), nullable=False),
        sa.Column("last_cycle_ms", sa.Float(), nullable=False),
    )
    op.create_index("ix_background_job_status_created", "background_jobs", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_background_job_status_created", table_name="background_jobs")
    op.drop_table("process_heartbeats")
