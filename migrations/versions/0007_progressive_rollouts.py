"""Add progressive rollout, metric analysis, and event evidence."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_progressive_rollouts"
down_revision: str | None = "0006_deployments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "progressive_rollouts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "deployment_id", sa.String(36), sa.ForeignKey("deployments.id"), nullable=False
        ),
        sa.Column("strategy", sa.String(30), nullable=False),
        sa.Column("state", sa.String(30), nullable=False),
        sa.Column("current_step", sa.String(40), nullable=False),
        sa.Column("traffic_weight", sa.Integer(), nullable=False),
        sa.Column("stable_digest", sa.String(100), nullable=False),
        sa.Column("candidate_digest", sa.String(100), nullable=False),
        sa.Column("auto_promote", sa.Boolean(), nullable=False),
        sa.Column("requires_approval", sa.Boolean(), nullable=False),
        sa.Column("approved_by", sa.String(120), nullable=True),
        sa.Column("thresholds", sa.JSON(), nullable=False),
        sa.Column("last_decision", sa.String(30), nullable=True),
        sa.Column("decision_reason", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("tenant_id", "deployment_id"),
    )
    op.create_index("ix_progressive_rollouts_tenant_id", "progressive_rollouts", ["tenant_id"])
    op.create_index(
        "ix_progressive_rollouts_deployment_id", "progressive_rollouts", ["deployment_id"]
    )
    op.create_index(
        "ix_progressive_rollout_tenant_created",
        "progressive_rollouts",
        ["tenant_id", "created_at"],
    )
    op.create_table(
        "rollout_analyses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "rollout_id",
            sa.String(36),
            sa.ForeignKey("progressive_rollouts.id"),
            nullable=False,
        ),
        sa.Column("source", sa.String(120), nullable=False),
        sa.Column("error_rate_percent", sa.Float(), nullable=False),
        sa.Column("p95_latency_ms", sa.Float(), nullable=False),
        sa.Column("availability_percent", sa.Float(), nullable=False),
        sa.Column("sample_count", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("failed_checks", sa.JSON(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_rollout_analyses_tenant_id", "rollout_analyses", ["tenant_id"])
    op.create_index("ix_rollout_analyses_rollout_id", "rollout_analyses", ["rollout_id"])
    op.create_index(
        "ix_rollout_analysis_tenant_observed",
        "rollout_analyses",
        ["tenant_id", "observed_at"],
    )
    op.create_table(
        "rollout_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column(
            "rollout_id",
            sa.String(36),
            sa.ForeignKey("progressive_rollouts.id"),
            nullable=False,
        ),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("from_state", sa.String(30), nullable=True),
        sa.Column("to_state", sa.String(30), nullable=False),
        sa.Column("actor_id", sa.String(120), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_rollout_events_tenant_id", "rollout_events", ["tenant_id"])
    op.create_index("ix_rollout_events_rollout_id", "rollout_events", ["rollout_id"])
    op.create_index(
        "ix_rollout_event_tenant_occurred",
        "rollout_events",
        ["tenant_id", "occurred_at"],
    )


def downgrade() -> None:
    op.drop_table("rollout_events")
    op.drop_table("rollout_analyses")
    op.drop_table("progressive_rollouts")
