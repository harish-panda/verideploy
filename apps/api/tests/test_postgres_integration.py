import os

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from conftest import cosign_report, cyclonedx_report, slsa_report, trivy_report
from fastapi import HTTPException
from sqlalchemy import create_engine, text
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


def test_postgres_non_owner_role_is_filtered_by_tenant_rls(postgres_engine):
    with postgres_engine.begin() as connection:
        alpha_id = connection.scalar(
            text(
                "INSERT INTO tenants (id, slug, name, created_at) "
                "VALUES ('00000000-0000-0000-0000-000000000001', 'rls-alpha', 'RLS Alpha', now()) "
                "RETURNING id"
            )
        )
        beta_id = connection.scalar(
            text(
                "INSERT INTO tenants (id, slug, name, created_at) "
                "VALUES ('00000000-0000-0000-0000-000000000002', 'rls-beta', 'RLS Beta', now()) "
                "RETURNING id"
            )
        )
        connection.execute(
            text(
                "INSERT INTO projects "
                "(id, tenant_id, slug, name, repository_url, created_at) VALUES "
                "('10000000-0000-0000-0000-000000000001', :alpha, 'alpha', 'Alpha', "
                "'https://example.com/alpha', now()), "
                "('10000000-0000-0000-0000-000000000002', :beta, 'beta', 'Beta', "
                "'https://example.com/beta', now())"
            ),
            {"alpha": alpha_id, "beta": beta_id},
        )
        connection.execute(
            text(
                "INSERT INTO users "
                "(id, tenant_id, email, display_name, password_hash, role, created_at) VALUES "
                "('20000000-0000-0000-0000-000000000001', :alpha, 'a@alpha.test', 'A', "
                "'scrypt$x', 'viewer', now()), "
                "('20000000-0000-0000-0000-000000000002', :beta, 'b@beta.test', 'B', "
                "'scrypt$x', 'viewer', now())"
            ),
            {"alpha": alpha_id, "beta": beta_id},
        )
        connection.execute(
            text(
                "INSERT INTO teams (id, tenant_id, slug, name, created_by, created_at) VALUES "
                "('30000000-0000-0000-0000-000000000001', :alpha, 'core', 'Alpha Core', "
                "'admin', now()), "
                "('30000000-0000-0000-0000-000000000002', :beta, 'core', 'Beta Core', "
                "'admin', now())"
            ),
            {"alpha": alpha_id, "beta": beta_id},
        )
        connection.execute(
            text(
                "INSERT INTO team_members "
                "(id, tenant_id, team_id, user_id, team_role, added_by, added_at) VALUES "
                "('40000000-0000-0000-0000-000000000001', :alpha, "
                "'30000000-0000-0000-0000-000000000001', "
                "'20000000-0000-0000-0000-000000000001', 'member', 'admin', now()), "
                "('40000000-0000-0000-0000-000000000002', :beta, "
                "'30000000-0000-0000-0000-000000000002', "
                "'20000000-0000-0000-0000-000000000002', 'member', 'admin', now())"
            ),
            {"alpha": alpha_id, "beta": beta_id},
        )
        connection.execute(text("DROP ROLE IF EXISTS verideploy_rls_test"))
        connection.execute(text("CREATE ROLE verideploy_rls_test NOLOGIN"))
        connection.execute(text("GRANT USAGE ON SCHEMA public TO verideploy_rls_test"))
        connection.execute(
            text("GRANT SELECT ON projects, users, teams, team_members TO verideploy_rls_test")
        )

    try:
        with postgres_engine.begin() as connection:
            connection.execute(text("SET LOCAL ROLE verideploy_rls_test"))
            connection.execute(
                text("SELECT set_config('verideploy.tenant_id', :tenant_id, true)"),
                {"tenant_id": alpha_id},
            )
            visible = connection.execute(text("SELECT tenant_id, slug FROM projects")).all()
            assert visible == [(alpha_id, "alpha")]
            members = connection.execute(text("SELECT tenant_id, email FROM users")).all()
            assert members == [(alpha_id, "a@alpha.test")]
            teams = connection.execute(text("SELECT tenant_id, name FROM teams")).all()
            assert teams == [(alpha_id, "Alpha Core")]
            links = connection.execute(text("SELECT tenant_id FROM team_members")).all()
            assert links == [(alpha_id,)]
    finally:
        with postgres_engine.begin() as connection:
            connection.execute(text("DROP OWNED BY verideploy_rls_test"))
            connection.execute(text("DROP ROLE IF EXISTS verideploy_rls_test"))


def test_postgres_every_tenant_owned_table_has_row_level_security(postgres_engine):
    tenant_tables = {
        table.name for table in Base.metadata.sorted_tables if "tenant_id" in table.columns
    }
    with postgres_engine.connect() as connection:
        protected = set(
            connection.scalars(
                text("SELECT relname FROM pg_class WHERE relrowsecurity AND relkind = 'r'")
            )
        )
    assert {"monitor_targets", "metric_points", "monitor_alerts", "teams"} <= tenant_tables
    assert tenant_tables - protected == set()


def test_postgres_filtered_lists_stats_and_inbox(postgres_engine):
    from verideploy.domain import queries

    with Session(postgres_engine) as session:
        tenant = service.create_tenant(session, TenantCreate(slug="lists", name="Lists"))
        identity = RequestIdentity(tenant_id=tenant.id, actor_id="dev@lists.test", role="developer")
        project = service.create_project(
            session,
            identity,
            ProjectCreate(slug="shop", name="Shop", repository_url="https://example.com/shop"),
        )
        workload = service.create_workload(
            session,
            identity,
            WorkloadCreate(
                project_id=project.id, name="Shop 100% API", workload_type="application"
            ),
        )
        for seed in "abc":
            service.create_release(
                session,
                identity,
                ReleaseCreate(
                    workload_id=workload.id,
                    commit_sha=seed * 40,
                    artifact_digest=f"sha256:{seed * 64}",
                ),
                f"postgres-list-{seed}",
            )
        items, total = queries.list_releases(
            session, identity, query="100%", sort="status", limit=2, offset=0
        )
        assert total == 3 and len(items) == 2
        assert items[0]["workload_name"] == "Shop 100% API"
        # An escaped wildcard matches the literal text only.
        assert queries.list_releases(session, identity, query="10_%")[1] == 0
        assert queries.release_stats(session, identity, team_id="shared")["pending"] == 3
        events, event_total = queries.list_audit_events(
            session, identity, action="release", outcome="success", limit=2
        )
        assert event_total == 3 and len(events) == 2
        assert queries.audit_stats(session, identity, query="RELEASE.CREATED")["all"] == 3
        assert queries.inbox(session, identity) == []


def test_postgres_audit_chain_seals_and_verifies(postgres_engine):
    from verideploy.domain import governance

    with Session(postgres_engine) as session:
        tenant = service.create_tenant(session, TenantCreate(slug="chain", name="Chain"))
        identity = RequestIdentity(tenant_id=tenant.id, actor_id="dev@chain.test", role="developer")
        for slug in ("one", "two", "three"):
            service.create_project(
                session,
                identity,
                ProjectCreate(slug=slug, name=slug.title(), repository_url=f"https://e.com/{slug}"),
            )
        # JSON details and timestamptz values must hash identically after the round trip.
        result = governance.verify_chain(session, identity)
        assert result["valid"] is True
        assert result["sealed_events"] == 3
        session.execute(text("UPDATE audit_events SET details = '{\"x\": 1}' WHERE sequence = 2"))
        session.commit()
        tampered = governance.verify_chain(session, identity)
        assert tampered["valid"] is False
        assert tampered["problems"][0]["sequence"] == 2


def test_postgres_job_claims_are_exclusive(postgres_engine):
    from verideploy import jobs
    from verideploy.domain.models import BackgroundJob

    with Session(postgres_engine) as session:
        tenant = service.create_tenant(session, TenantCreate(slug="claims", name="Claims"))
        identity = RequestIdentity(
            tenant_id=tenant.id, actor_id="dev@claims.test", role="developer"
        )
        project = service.create_project(
            session,
            identity,
            ProjectCreate(slug="svc", name="Service", repository_url="https://e.com/svc"),
        )
        workload = service.create_workload(
            session,
            identity,
            WorkloadCreate(project_id=project.id, name="Svc API", workload_type="application"),
        )
        release, _ = service.create_release(
            session,
            identity,
            ReleaseCreate(
                workload_id=workload.id, commit_sha="f" * 40, artifact_digest=f"sha256:{'f' * 64}"
            ),
            "postgres-claims-release",
        )
        job_id = service.enqueue_evaluation(session, identity, release.id).id
    with Session(postgres_engine) as first, Session(postgres_engine) as second:
        assert jobs.claim_job(first, job_id) is True
        assert jobs.claim_job(second, job_id) is False
        assert first.get(BackgroundJob, job_id).attempts == 1
