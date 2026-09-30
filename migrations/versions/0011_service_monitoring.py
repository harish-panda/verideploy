"""Add monitoring targets, per-minute metric points and SLO alerts (ADR 0026)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_service_monitoring"
down_revision: str | None = "0010_teams_and_ownership"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_TENANT_TABLES = ("monitor_targets", "metric_points", "monitor_alerts")


def owned_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("workload_id", sa.String(36), sa.ForeignKey("workloads.id"), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "monitor_targets",
        *owned_columns(),
        sa.Column("health_url", sa.String(500), nullable=True),
        sa.Column("metrics_url", sa.String(500), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("slo_availability_percent", sa.Float(), nullable=False),
        sa.Column("slo_p95_latency_ms", sa.Integer(), nullable=False),
        sa.Column("slo_error_rate_percent", sa.Float(), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_status", sa.String(20), nullable=False),
        sa.Column("last_error", sa.String(80), nullable=True),
        sa.Column("scrape_state", sa.JSON(), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "workload_id"),
    )
    op.create_index("ix_monitor_targets_tenant_id", "monitor_targets", ["tenant_id"])
    op.create_index("ix_monitor_targets_workload_id", "monitor_targets", ["workload_id"])

    op.create_table(
        "metric_points",
        *owned_columns(),
        sa.Column("bucket_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.Column("error_count", sa.Integer(), nullable=False),
        sa.Column("latency_buckets", sa.JSON(), nullable=False),
        sa.Column("latency_sum_ms", sa.Float(), nullable=False),
        sa.Column("probe_count", sa.Integer(), nullable=False),
        sa.Column("probe_failures", sa.Integer(), nullable=False),
        sa.Column("probe_latency_sum_ms", sa.Float(), nullable=False),
        sa.Column("cpu_percent", sa.Float(), nullable=True),
        sa.Column("memory_mb", sa.Float(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "workload_id", "bucket_start"),
    )
    op.create_index("ix_metric_points_tenant_id", "metric_points", ["tenant_id"])
    op.create_index("ix_metric_points_workload_id", "metric_points", ["workload_id"])
    op.create_index(
        "ix_metric_point_workload_bucket",
        "metric_points",
        ["tenant_id", "workload_id", "bucket_start"],
    )

    op.create_table(
        "monitor_alerts",
        *owned_columns(),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("summary", sa.String(500), nullable=False),
        sa.Column("observed_value", sa.Float(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("release_id", sa.String(36), sa.ForeignKey("releases.id"), nullable=True),
        sa.Column("rollback_recommended", sa.Boolean(), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_by", sa.String(120), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_monitor_alerts_tenant_id", "monitor_alerts", ["tenant_id"])
    op.create_index("ix_monitor_alerts_workload_id", "monitor_alerts", ["workload_id"])
    op.create_index("ix_monitor_alert_tenant_state", "monitor_alerts", ["tenant_id", "state"])
    op.create_index(
        "ix_monitor_alert_workload", "monitor_alerts", ["tenant_id", "workload_id", "kind"]
    )

    if op.get_bind().dialect.name == "postgresql":
        for table_name in NEW_TENANT_TABLES:
            op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY {table_name}_tenant_isolation ON {table_name} "
                "USING (tenant_id = current_setting('verideploy.tenant_id', true)) "
                "WITH CHECK (tenant_id = current_setting('verideploy.tenant_id', true))"
            )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table_name in NEW_TENANT_TABLES:
            op.execute(f"DROP POLICY {table_name}_tenant_isolation ON {table_name}")
            op.execute(f"ALTER TABLE {table_name} DISABLE ROW LEVEL SECURITY")
    for table_name in reversed(NEW_TENANT_TABLES):
        op.drop_table(table_name)
