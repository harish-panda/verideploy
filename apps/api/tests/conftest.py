import os
import tempfile

import pytest
from fastapi.testclient import TestClient

database_file = tempfile.NamedTemporaryFile(prefix="verideploy-test-", suffix=".db", delete=False)
database_file.close()
os.environ["VERIDEPLOY_DATABASE_URL"] = f"sqlite:///{database_file.name}"

from verideploy.database import Base, engine  # noqa: E402
from verideploy.main import app  # noqa: E402
from verideploy.migrations import upgrade_database  # noqa: E402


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
    response = client.post("/api/v1/tenants", json={"slug": "alpha", "name": "Alpha Team"})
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
