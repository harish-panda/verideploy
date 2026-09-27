from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import PLATFORM_HEADERS, upload_evidence
from test_release_flow import all_safe_evidence


def test_health_and_openapi_contract_are_available(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ready"}
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "verideploy_releases_total" in metrics.text
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "VeriDeploy Control Plane"
    assert "/api/v1/releases/{release_id}/evaluate" in schema["paths"]


@pytest.mark.parametrize(
    ("payload", "invalid_field"),
    [
        ({"slug": "UPPERCASE", "name": "Valid Name"}, "slug"),
        ({"slug": "a", "name": "Valid Name"}, "slug"),
        ({"slug": "valid-slug", "name": "x"}, "name"),
    ],
)
def test_tenant_validation_rejects_invalid_input(client, payload, invalid_field):
    response = client.post("/api/v1/tenants", headers=PLATFORM_HEADERS, json=payload)
    assert response.status_code == 422
    assert any(error["loc"][-1] == invalid_field for error in response.json()["detail"])


def test_duplicate_tenant_returns_explainable_conflict(client, tenant):
    response = client.post(
        "/api/v1/tenants",
        headers=PLATFORM_HEADERS,
        json={"slug": tenant["slug"], "name": "Duplicate"},
    )
    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "tenant_slug_conflict",
        "message": "An organization with the short name 'alpha' already exists.",
    }


def test_unknown_tenant_is_indistinguishable_from_missing_resource(client):
    response = client.post(
        "/api/v1/projects",
        headers={"X-Tenant-ID": "unknown", "X-Actor-ID": "attacker"},
        json={"slug": "demo", "name": "Demo", "repository_url": "https://example.com/repo"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Organization not found"


def test_duplicate_project_returns_conflict(client, headers):
    body = {"slug": "demo", "name": "Demo", "repository_url": "https://example.com/repo"}
    assert client.post("/api/v1/projects", headers=headers, json=body).status_code == 201
    response = client.post("/api/v1/projects", headers=headers, json=body)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "project_slug_conflict"


def test_workload_cannot_reference_another_tenants_project(client, tenant):
    beta = client.post(
        "/api/v1/tenants", headers=PLATFORM_HEADERS, json={"slug": "beta", "name": "Beta Team"}
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta-user"}
    project = client.post(
        "/api/v1/projects",
        headers=beta_headers,
        json={
            "slug": "private",
            "name": "Private",
            "repository_url": "https://example.com/private",
        },
    ).json()
    alpha_headers = {"X-Tenant-ID": tenant["id"], "X-Actor-ID": "alpha-user"}
    response = client.post(
        "/api/v1/workloads",
        headers=alpha_headers,
        json={"project_id": project["id"], "name": "Intruder", "workload_type": "application"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Project not found"


@pytest.mark.parametrize(
    "body",
    [
        {"workload_id": "unknown", "commit_sha": "not-hex", "artifact_digest": "latest"},
        {"workload_id": "unknown", "commit_sha": "a" * 40, "artifact_digest": "sha256:short"},
    ],
)
def test_release_identity_validation_rejects_mutable_or_malformed_values(client, headers, body):
    assert client.post("/api/v1/releases", headers=headers, json=body).status_code == 422


def test_duplicate_artifact_release_returns_conflict(client, headers, release):
    response = client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": "different-release-001"},
        json={
            "workload_id": release["workload_id"],
            "commit_sha": "d" * 40,
            "artifact_digest": release["artifact_digest"],
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "release_artifact_conflict"


def test_release_creation_requires_idempotency_key(client, headers):
    response = client.post(
        "/api/v1/releases",
        headers=headers,
        json={
            "workload_id": "unknown",
            "commit_sha": "a" * 40,
            "artifact_digest": f"sha256:{'b' * 64}",
        },
    )
    assert response.status_code == 422
    assert any(error["loc"][-1] == "Idempotency-Key" for error in response.json()["detail"])


def test_release_creation_replays_same_key_and_payload(client, headers, release):
    response = client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": "fixture-release-001"},
        json={
            "workload_id": release["workload_id"],
            "commit_sha": release["commit_sha"],
            "artifact_digest": release["artifact_digest"],
        },
    )
    assert response.status_code == 201
    assert response.headers["Idempotency-Replayed"] == "true"
    assert response.json()["id"] == release["id"]


def test_release_creation_rejects_key_reuse_with_different_payload(client, headers, release):
    response = client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": "fixture-release-001"},
        json={
            "workload_id": release["workload_id"],
            "commit_sha": "d" * 40,
            "artifact_digest": f"sha256:{'e' * 64}",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "idempotency_key_reused"


def test_concurrent_release_retries_create_one_resource(client, headers):
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"slug": "race", "name": "Race", "repository_url": "https://example.com/race"},
    ).json()
    workload = client.post(
        "/api/v1/workloads",
        headers=headers,
        json={"project_id": project["id"], "name": "Race API", "workload_type": "application"},
    ).json()
    request = {
        "workload_id": workload["id"],
        "commit_sha": "f" * 40,
        "artifact_digest": f"sha256:{'a' * 64}",
    }
    retry_headers = {**headers, "Idempotency-Key": "concurrent-release-001"}

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(
            executor.map(
                lambda _: client.post("/api/v1/releases", headers=retry_headers, json=request),
                range(2),
            )
        )

    assert [response.status_code for response in responses] == [201, 201]
    assert len({response.json()["id"] for response in responses}) == 1
    assert {response.headers["Idempotency-Replayed"] for response in responses} == {"false", "true"}


@pytest.mark.parametrize(
    ("kind", "payload"),
    [
        ("sbom", {}),
        ("sbom", {"components": -1}),
        ("vulnerability_scan", {"critical": 0}),
        ("vulnerability_scan", {"critical": -1, "high": 0}),
        ("secret_scan", {"findings": "zero"}),
        ("signature", {"verified": "yes"}),
    ],
)
def test_evidence_payload_validation_is_kind_specific(client, headers, release, kind, payload):
    response = client.post(
        f"/api/v1/releases/{release['id']}/evidence",
        headers=headers,
        json={
            "kind": kind,
            "status": "pass",
            "source": "edge-case-test",
            "content_hash": "e" * 64,
            "payload": payload,
        },
    )
    assert response.status_code == 422


def test_evidence_replacement_is_singleton_and_audited(client, headers, release):
    first = upload_evidence(client, headers, release["id"], "sbom", {"components": 1})
    second = client.post(
        f"/api/v1/releases/{release['id']}/evidence",
        headers=headers,
        json={
            "kind": "sbom",
            "status": "pass",
            "source": "updated-fixture",
            "content_hash": "f" * 64,
            "payload": {"components": 2},
        },
    ).json()
    assert second["id"] == first["id"]
    detail = client.get(f"/api/v1/releases/{release['id']}", headers=headers).json()
    assert len(detail["evidence"]) == 1
    assert detail["evidence"][0]["payload"]["components"] == 2
    actions = [
        event["action"] for event in client.get("/api/v1/audit-events", headers=headers).json()
    ]
    assert "evidence.replaced" in actions


@pytest.mark.parametrize(
    ("kind", "payload", "status", "rule_id"),
    [
        ("secret_scan", {"findings": 1}, "fail", "secrets.none_detected"),
        ("signature", {"verified": False}, "fail", "artifact.signature_verified"),
        ("sbom", {"components": 0}, "unavailable", "evidence.sbom.available"),
    ],
)
def test_security_failures_block_with_expected_rule(
    client, headers, release, kind, payload, status, rule_id
):
    all_safe_evidence(client, headers, release["id"])
    upload_evidence(client, headers, release["id"], kind, payload, status=status)
    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers).json()
    failed_rule_ids = {
        rule["rule_id"] for rule in decision["rule_results"] if rule["outcome"] == "fail"
    }
    assert decision["outcome"] == "blocked"
    assert rule_id in failed_rule_ids


def test_unknown_release_operations_do_not_leak_information(client, headers):
    assert client.get("/api/v1/releases/unknown", headers=headers).status_code == 404
    assert client.post("/api/v1/releases/unknown/evaluate", headers=headers).status_code == 404


def test_audit_events_are_isolated_between_tenants(client, headers, release):
    beta = client.post(
        "/api/v1/tenants", headers=PLATFORM_HEADERS, json={"slug": "beta", "name": "Beta Team"}
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta-user"}
    beta_events = client.get("/api/v1/audit-events", headers=beta_headers).json()
    alpha_events = client.get("/api/v1/audit-events", headers=headers).json()
    assert beta_events == []
    assert alpha_events
    assert all(event["target_id"] != release["id"] for event in beta_events)
