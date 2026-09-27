from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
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
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
