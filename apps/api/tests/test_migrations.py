from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from verideploy.database import Base
from verideploy.migrations import alembic_config

DOMAIN_TABLES = {
    "tenants",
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
    "users",
    "teams",
    "team_members",
    "monitor_targets",
    "metric_points",
    "monitor_alerts",
    "audit_chain_heads",
    "process_heartbeats",
}


def test_initial_migration_upgrade_downgrade_and_reupgrade(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'migration.db'}"
    config = alembic_config(database_url)
    engine = create_engine(database_url)

    command.upgrade(config, "head")
    assert DOMAIN_TABLES <= set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
        assert revision == "0013_worker_and_heartbeats"
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []

    command.downgrade(config, "base")
    assert DOMAIN_TABLES.isdisjoint(inspect(engine).get_table_names())

    command.upgrade(config, "head")
    assert DOMAIN_TABLES <= set(inspect(engine).get_table_names())
