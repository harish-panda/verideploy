"""Add GitOps deployment and runtime verification records."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_deployments"
down_revision: str | None = "0005_supply_chain_evidence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "deployments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("release_id", sa.String(36), sa.ForeignKey("releases.id"), nullable=False),
        sa.Column("environment", sa.String(40), nullable=False),
        sa.Column("namespace", sa.String(63), nullable=False),
        sa.Column("strategy", sa.String(30), nullable=False),
        sa.Column("state", sa.String(30), nullable=False),
        sa.Column("sync_status", sa.String(20), nullable=False),
        sa.Column("health_status", sa.String(20), nullable=False),
        sa.Column("gitops_revision", sa.String(64), nullable=False),
        sa.Column("desired_digest", sa.String(100), nullable=False),
        sa.Column("observed_digest", sa.String(100), nullable=True),
        sa.Column("replicas_desired", sa.Integer(), nullable=False),
        sa.Column("replicas_ready", sa.Integer(), nullable=False),
        sa.Column("desired_manifest", sa.JSON(), nullable=False),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "release_id", "environment"),
    )
    op.create_index("ix_deployments_tenant_id", "deployments", ["tenant_id"])
    op.create_index("ix_deployments_release_id", "deployments", ["release_id"])
    op.create_index("ix_deployment_tenant_created", "deployments", ["tenant_id", "created_at"])
    op.create_table(
        "deployment_verifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("deployment_id", sa.String(36), sa.ForeignKey("deployments.id"), nullable=False),
        sa.Column("check_name", sa.String(80), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("observed_value", sa.String(500), nullable=False),
        sa.Column("expected_value", sa.String(500), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_deployment_verifications_tenant_id", "deployment_verifications", ["tenant_id"]
    )
    op.create_index(
        "ix_deployment_verifications_deployment_id",
        "deployment_verifications",
        ["deployment_id"],
    )
    op.create_index(
        "ix_deployment_verification_tenant_checked",
        "deployment_verifications",
        ["tenant_id", "checked_at"],
    )


def downgrade() -> None:
    op.drop_table("deployment_verifications")
    op.drop_table("deployments")
