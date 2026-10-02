"""Add two-step sign-in: TOTP secrets, recovery codes and the organization policy (ADR 0033)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014_two_step_sign_in"
down_revision: str | None = "0013_worker_and_heartbeats"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # users and tenant_controls already have row-level security; new columns inherit it.
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("mfa_secret", sa.String(255), nullable=True))
        batch.add_column(sa.Column("mfa_pending_secret", sa.String(255), nullable=True))
        batch.add_column(sa.Column("mfa_enabled_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(
            sa.Column("mfa_recovery_hashes", sa.JSON(), nullable=False, server_default="[]")
        )
        batch.add_column(sa.Column("mfa_last_step", sa.Integer(), nullable=True))
        batch.add_column(
            sa.Column("mfa_failed_attempts", sa.Integer(), nullable=False, server_default="0")
        )
        batch.add_column(sa.Column("mfa_locked_until", sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table("tenant_controls") as batch:
        batch.add_column(
            sa.Column("require_mfa", sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade() -> None:
    with op.batch_alter_table("tenant_controls") as batch:
        batch.drop_column("require_mfa")
    with op.batch_alter_table("users") as batch:
        for column in (
            "mfa_locked_until",
            "mfa_failed_attempts",
            "mfa_last_step",
            "mfa_recovery_hashes",
            "mfa_enabled_at",
            "mfa_pending_secret",
            "mfa_secret",
        ):
            batch.drop_column(column)
