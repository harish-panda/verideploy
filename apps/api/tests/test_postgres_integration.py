import os

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.database import Base
from verideploy.domain import service
from verideploy.migrations import alembic_config
from verideploy.schemas import (
    EvidenceCreate,
    ProjectCreate,
    ReleaseCreate,
    TenantCreate,
    WorkloadCreate,
)

POSTGRES_URL = os.getenv("VERIDEPLOY_TEST_POSTGRES_URL")
pytestmark = pytest.mark.postgres


@pytest.fixture
def postgres_engine():
    if not POSTGRES_URL:
        pytest.skip("VERIDEPLOY_TEST_POSTGRES_URL is not configured")
    engine = create_engine(POSTGRES_URL, pool_pre_ping=True)
    config = alembic_config(POSTGRES_URL)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    try:
        yield engine
    finally:
        command.downgrade(config, "base")
        engine.dispose()


def test_postgres_schema_and_release_decision_flow(postgres_engine):
    with postgres_engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []

    with Session(postgres_engine) as session:
        tenant = service.create_tenant(session, TenantCreate(slug="postgres", name="PostgreSQL"))
        identity = RequestIdentity(tenant_id=tenant.id, actor_id="integration", role="developer")
        project = service.create_project(
            session,
            identity,
            ProjectCreate(
                slug="release-safety",
                name="Release Safety",
                repository_url="https://example.com/postgres",
            ),
        )
        workload = service.create_workload(
            session,
            identity,
            WorkloadCreate(
                project_id=project.id, name="PostgreSQL API", workload_type="application"
            ),
        )
        release, replayed = service.create_release(
            session,
            identity,
            ReleaseCreate(
                workload_id=workload.id,
                commit_sha="a" * 40,
                artifact_digest=f"sha256:{'b' * 64}",
            ),
            "postgres-integration-release",
        )
        assert replayed is False
        evidence = [
            ("sbom", {"components": 4}),
            ("vulnerability_scan", {"critical": 0, "high": 0}),
            ("secret_scan", {"findings": 0}),
            ("signature", {"verified": True}),
        ]
        for kind, payload in evidence:
            service.add_evidence(
                session,
                identity,
                release.id,
                EvidenceCreate(
                    kind=kind,
                    status="pass",
                    source="postgres-integration",
                    content_hash="c" * 64,
                    payload=payload,
                ),
            )
        assert service.evaluate_release(session, identity, release.id).outcome == "approved"

        with pytest.raises(HTTPException) as denial:
            service.get_release(
                session,
                RequestIdentity(tenant_id="another-tenant", actor_id="attacker", role="viewer"),
                release.id,
            )
        assert denial.value.status_code == 404
