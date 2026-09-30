from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from verideploy.config import get_settings


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str):
    if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
        database_path = Path(database_url.removeprefix("sqlite:///"))
        database_path.parent.mkdir(parents=True, exist_ok=True)
    if database_url.startswith("sqlite"):
        return create_engine(
            database_url, connect_args={"check_same_thread": False}, pool_pre_ping=True
        )
    settings = get_settings()
    # Each API replica and worker holds its own pool; size them against the server's limit.
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
    )


engine = build_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


def bind_tenant(session: Session, tenant_id: str) -> None:
    """Bind PostgreSQL RLS to this transaction before tenant-owned queries."""
    if session.get_bind().dialect.name == "postgresql":
        session.execute(
            text("SELECT set_config('verideploy.tenant_id', :tenant_id, true)"),
            {"tenant_id": tenant_id},
        )
