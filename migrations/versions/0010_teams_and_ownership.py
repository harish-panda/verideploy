"""Add teams, team-owned projects, member deactivation and organization suspension (ADR 0025)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_teams_and_ownership"
down_revision: str | None = "0009_tenant_users"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_TENANT_TABLES = ("teams", "team_members")


def upgrade() -> None:
    op.create_table(
        "teams",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("slug", sa.String(63), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("created_by", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "slug"),
    )
    op.create_index("ix_teams_tenant_id", "teams", ["tenant_id"])
    op.create_table(
        "team_members",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("team_id", sa.String(36), sa.ForeignKey("teams.id"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("team_role", sa.String(20), nullable=False),
        sa.Column("added_by", sa.String(120), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "team_id", "user_id"),
    )
    op.create_index("ix_team_members_tenant_id", "team_members", ["tenant_id"])
    op.create_index("ix_team_members_team_id", "team_members", ["team_id"])
    op.create_index("ix_team_members_user_id", "team_members", ["user_id"])

    # Batch mode recreates the table on SQLite, which cannot add a foreign key in place.
    # Existing projects keep a NULL team and stay shared until an admin assigns an owner.
    with op.batch_alter_table("projects") as batch:
        batch.add_column(sa.Column("team_id", sa.String(36), nullable=True))
        batch.create_foreign_key("fk_projects_team_id_teams", "teams", ["team_id"], ["id"])
        batch.create_index("ix_projects_team_id", ["team_id"])

    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "tenants",
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
    )
    op.add_column(
        "tenant_controls",
        sa.Column(
            "require_team_ownership", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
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
    for table_name, column_name in (
        ("tenant_controls", "require_team_ownership"),
        ("tenants", "status"),
        ("users", "is_active"),
    ):
        with op.batch_alter_table(table_name) as batch:
            batch.drop_column(column_name)
    with op.batch_alter_table("projects") as batch:
        batch.drop_index("ix_projects_team_id")
        batch.drop_constraint("fk_projects_team_id_teams", type_="foreignkey")
        batch.drop_column("team_id")
    op.drop_index("ix_team_members_user_id", table_name="team_members")
    op.drop_index("ix_team_members_team_id", table_name="team_members")
    op.drop_index("ix_team_members_tenant_id", table_name="team_members")
    op.drop_table("team_members")
    op.drop_index("ix_teams_tenant_id", table_name="teams")
    op.drop_table("teams")
