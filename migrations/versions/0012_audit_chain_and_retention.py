"""Seal the audit trail into a hash chain; add legal holds and evidence pruning (ADR 0028)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_audit_chain_and_retention"
down_revision: str | None = "0011_service_monitoring"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Existing events stay unsealed; the application seals them in order on its first pass.
    with op.batch_alter_table("audit_events") as batch:
        batch.add_column(sa.Column("sequence", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("previous_hash", sa.String(64), nullable=True))
        batch.add_column(sa.Column("event_hash", sa.String(64), nullable=True))
        batch.create_unique_constraint("uq_audit_events_tenant_sequence", ["tenant_id", "sequence"])
    op.create_table(
        "audit_chain_heads",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_hash", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_audit_chain_heads_tenant_id", "audit_chain_heads", ["tenant_id"], unique=True
    )
    with op.batch_alter_table("releases") as batch:
        batch.add_column(
            sa.Column("legal_hold", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch.add_column(sa.Column("legal_hold_reason", sa.String(500), nullable=True))
        batch.add_column(sa.Column("legal_hold_by", sa.String(120), nullable=True))
        batch.add_column(sa.Column("legal_hold_at", sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table("evidence") as batch:
        batch.add_column(sa.Column("pruned_at", sa.DateTime(timezone=True), nullable=True))

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE audit_chain_heads ENABLE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY audit_chain_heads_tenant_isolation ON audit_chain_heads "
            "USING (tenant_id = current_setting('verideploy.tenant_id', true)) "
            "WITH CHECK (tenant_id = current_setting('verideploy.tenant_id', true))"
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP POLICY audit_chain_heads_tenant_isolation ON audit_chain_heads")
    with op.batch_alter_table("evidence") as batch:
        batch.drop_column("pruned_at")
    with op.batch_alter_table("releases") as batch:
        for column in ("legal_hold_at", "legal_hold_by", "legal_hold_reason", "legal_hold"):
            batch.drop_column(column)
    op.drop_index("ix_audit_chain_heads_tenant_id", table_name="audit_chain_heads")
    op.drop_table("audit_chain_heads")
    with op.batch_alter_table("audit_events") as batch:
        batch.drop_constraint("uq_audit_events_tenant_sequence", type_="unique")
        for column in ("event_hash", "previous_hash", "sequence"):
            batch.drop_column(column)
