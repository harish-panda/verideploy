from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool, text
from verideploy.config import get_settings
from verideploy.database import Base
from verideploy.domain import models  # noqa: F401

config = context.config
if config.config_file_name:
    # Keep uvicorn and application loggers alive when migrations run inside API startup.
    fileConfig(config.config_file_name, disable_existing_loggers=False)
database_url = config.attributes.get("database_url_override", get_settings().database_url)
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
target_metadata = Base.metadata
# Any fixed 64-bit number shared by every VeriDeploy process.
MIGRATION_LOCK_KEY = 7_424_931_806


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        postgres = connection.dialect.name == "postgresql"
        if postgres:
            # API replicas and workers all migrate on startup. The advisory lock makes them take
            # turns: the first upgrades, the rest wait and then find nothing to do (ADR 0029).
            connection.execute(text("SELECT pg_advisory_lock(:key)"), {"key": MIGRATION_LOCK_KEY})
            connection.commit()
        try:
            context.configure(
                connection=connection, target_metadata=target_metadata, compare_type=True
            )
            with context.begin_transaction():
                context.run_migrations()
        finally:
            if postgres:
                connection.execute(
                    text("SELECT pg_advisory_unlock(:key)"), {"key": MIGRATION_LOCK_KEY}
                )
                connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
