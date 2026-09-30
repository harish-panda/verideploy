import os
import tempfile

import pytest
from fastapi.testclient import TestClient

database_file = tempfile.NamedTemporaryFile(prefix="verideploy-test-", suffix=".db", delete=False)
database_file.close()
os.environ["VERIDEPLOY_DATABASE_URL"] = f"sqlite:///{database_file.name}"
# Tests drive the monitoring collector directly instead of through the background loop.
os.environ["VERIDEPLOY_MONITORING_ENABLED"] = "false"
os.environ["VERIDEPLOY_BACKGROUND_ENABLED"] = "false"

from verideploy.database import Base, engine  # noqa: E402
from verideploy.main import app  # noqa: E402
from verideploy.migrations import upgrade_database  # noqa: E402

# Development headers for a platform admin; only platform admins may create tenants.
PLATFORM_HEADERS = {
    "X-Tenant-ID": "platform",
    "X-Actor-ID": "platform-admin",
    "X-Role": "platform_admin",
}


@pytest.fixture
def client():
    Base.metadata.drop_all(bind=engine)
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")
    upgrade_database()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def tenant(client):
    response = client.post(
        "/api/v1/tenants", headers=PLATFORM_HEADERS, json={"slug": "alpha", "name": "Alpha Team"}
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def headers(tenant):
    return {"X-Tenant-ID": tenant["id"], "X-Actor-ID": "harish", "X-Role": "developer"}


@pytest.fixture
def release(client, headers):
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"slug": "demo", "name": "Demo", "repository_url": "https://github.com/example/demo"},
    ).json()
    workload = client.post(
        "/api/v1/workloads",
        headers=headers,
        json={"project_id": project["id"], "name": "Demo API", "workload_type": "application"},
    ).json()
    response = client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": "fixture-release-001"},
        json={
            "workload_id": workload["id"],
            "commit_sha": "a" * 40,
            "artifact_digest": f"sha256:{'b' * 64}",
        },
    )
    assert response.status_code == 201
    return response.json()


def upload_evidence(client, headers, release_id, kind, payload, status="pass"):
    response = client.post(
        f"/api/v1/releases/{release_id}/evidence",
        headers=headers,
        json={
            "kind": kind,
            "status": status,
            "source": "phase1-fixture",
            "content_hash": "c" * 64,
            "payload": payload,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def cyclonedx_report():
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "metadata": {
            "tools": {
                "components": [{"type": "application", "name": "syft", "version": "1.20.0-test"}]
            }
        },
        "components": [
            {"type": "library", "name": "fastapi", "version": "0.115.0"},
            {"type": "library", "name": "sqlalchemy", "version": "2.0.0"},
        ],
    }


def trivy_report(*, critical=0, high=0):
    vulnerabilities = []
    for severity, count in (("CRITICAL", critical), ("HIGH", high)):
        vulnerabilities.extend(
            {
                "VulnerabilityID": f"CVE-2026-{severity}-{index}",
                "PkgName": "demo-package",
                "InstalledVersion": "1.0.0",
                "FixedVersion": "1.0.1",
                "Severity": severity,
            }
            for index in range(count)
        )
    return {
        "SchemaVersion": 2,
        "ArtifactName": "verideploy-demo:fixture",
        "ArtifactType": "container_image",
        "Results": [{"Target": "demo", "Class": "os-pkgs", "Vulnerabilities": vulnerabilities}],
    }


def cosign_report(subject_digest):
    return [
        {
            "critical": {
                "identity": {"docker-reference": "ghcr.io/verideploy/demo"},
                "image": {"docker-manifest-digest": subject_digest},
                "type": "cosign container image signature",
            },
            "optional": {
                "Issuer": "https://token.actions.githubusercontent.com",
                "Subject": "https://github.com/verideploy/demo/.github/workflows/build.yml@refs/heads/main",
            },
        }
    ]


def slsa_report(subject_digest):
    return {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": "ghcr.io/verideploy/demo", "digest": {"sha256": subject_digest[7:]}}],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {"buildType": "https://actions.github.io/buildtypes/workflow/v1"},
            "runDetails": {"builder": {"id": "https://github.com/actions/runner"}},
        },
    }


def upload_supply_chain_evidence(
    client,
    headers,
    release,
    *,
    critical=0,
    high=0,
    secret_findings=None,
    signature_verified=True,
    provenance_verified=True,
):
    release_id = release["id"]
    digest = release["artifact_digest"]
    requests = [
        (
            "sbom",
            {"subject_digest": digest, "report": cyclonedx_report()},
        ),
        (
            "vulnerabilities",
            {
                "subject_digest": digest,
                "tool_version": "0.69.1-test",
                "report": trivy_report(critical=critical, high=high),
            },
        ),
        (
            "secrets",
            {
                "subject_digest": digest,
                "tool_version": "8.30.0-test",
                "report": secret_findings or [],
            },
        ),
        (
            "signature",
            {
                "subject_digest": digest,
                "tool_version": "2.6.1-test",
                "verified": signature_verified,
                "report": cosign_report(digest) if signature_verified else [],
                "failure_reason": None if signature_verified else "no_matching_signature",
            },
        ),
        (
            "provenance",
            {
                "subject_digest": digest,
                "tool_version": "2.6.1-test",
                "verified": provenance_verified,
                "report": slsa_report(digest),
                "failure_reason": None if provenance_verified else "verification_error",
            },
        ),
    ]
    uploaded = []
    for endpoint, body in requests:
        response = client.post(
            f"/api/v1/releases/{release_id}/evidence/{endpoint}",
            headers=headers,
            json=body,
        )
        assert response.status_code == 200, response.text
        uploaded.append(response.json())
    return uploaded
