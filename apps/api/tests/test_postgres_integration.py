import os

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from conftest import cosign_report, cyclonedx_report, slsa_report, trivy_report
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.database import Base
from verideploy.domain import service
from verideploy.migrations import alembic_config
from verideploy.schemas import (
    ProjectCreate,
    ProvenanceReportCreate,
    ReleaseCreate,
    SBOMReportCreate,
    SecretReportCreate,
    SignatureReportCreate,
    TenantCreate,
    VulnerabilityReportCreate,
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
        digest = release.artifact_digest
        service.add_sbom_report(
            session,
            identity,
            release.id,
            SBOMReportCreate(subject_digest=digest, report=cyclonedx_report()),
        )
        service.add_vulnerability_report(
            session,
            identity,
            release.id,
            VulnerabilityReportCreate(
                subject_digest=digest,
                tool_version="0.69.1-test",
                report=trivy_report(),
            ),
        )
        service.add_secret_report(
            session,
            identity,
            release.id,
            SecretReportCreate(subject_digest=digest, tool_version="8.30.0-test", report=[]),
        )
        service.add_signature_report(
            session,
            identity,
            release.id,
            SignatureReportCreate(
                subject_digest=digest,
                tool_version="2.6.1-test",
                verified=True,
                report=cosign_report(digest),
            ),
        )
        service.add_provenance_report(
            session,
            identity,
            release.id,
            ProvenanceReportCreate(
                subject_digest=digest,
                tool_version="2.6.1-test",
                verified=True,
                report=slsa_report(digest),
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
