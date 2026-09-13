"""Add non-destructive tenant quotas and retention configuration."""

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision: str = "0008_agentic_tenant_hardening"
down_revision: str | None = "0007_progressive_rollouts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TENANT_TABLES = (
    "projects",
    "workloads",
    "releases",
    "evidence",
    "decisions",
    "rule_results",
    "audit_events",
    "idempotency_records",
    "background_jobs",
    "deployments",
    "deployment_verifications",
    "progressive_rollouts",
    "rollout_analyses",
    "rollout_events",
    "tenant_controls",
)


def upgrade() -> None:
    op.create_table(
        "tenant_controls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("max_projects", sa.Integer(), nullable=False),
        sa.Column("max_workloads_per_project", sa.Integer(), nullable=False),
        sa.Column("max_releases_per_workload", sa.Integer(), nullable=False),
        sa.Column("evidence_retention_days", sa.Integer(), nullable=False),
        sa.Column("audit_retention_days", sa.Integer(), nullable=False),
        sa.Column("updated_by", sa.String(120), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tenant_controls_tenant_id", "tenant_controls", ["tenant_id"], unique=True)

    tenant_table = sa.table("tenants", sa.column("id", sa.String(36)))
    controls_table = sa.table(
        "tenant_controls",
        sa.column("id", sa.String(36)),
        sa.column("tenant_id", sa.String(36)),
        sa.column("max_projects", sa.Integer()),
        sa.column("max_workloads_per_project", sa.Integer()),
        sa.column("max_releases_per_workload", sa.Integer()),
        sa.column("evidence_retention_days", sa.Integer()),
        sa.column("audit_retention_days", sa.Integer()),
        sa.column("updated_by", sa.String(120)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    connection = op.get_bind()
    for tenant_id in connection.execute(sa.select(tenant_table.c.id)).scalars():
        connection.execute(
            controls_table.insert().values(
                id=str(uuid4()),
                tenant_id=tenant_id,
                max_projects=25,
                max_workloads_per_project=25,
                max_releases_per_workload=100,
                evidence_retention_days=90,
                audit_retention_days=365,
                updated_by=None,
                updated_at=sa.func.now(),
            )
        )

    if connection.dialect.name == "postgresql":
        for table_name in TENANT_TABLES:
            op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY {table_name}_tenant_isolation ON {table_name} "
                "USING (tenant_id = current_setting('verideploy.tenant_id', true)) "
                "WITH CHECK (tenant_id = current_setting('verideploy.tenant_id', true))"
            )


def downgrade() -> None:
    connection = op.get_bind()
    if connection.dialect.name == "postgresql":
        for table_name in TENANT_TABLES:
            op.execute(f"DROP POLICY {table_name}_tenant_isolation ON {table_name}")
            op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY")
    op.drop_table("tenant_controls")
