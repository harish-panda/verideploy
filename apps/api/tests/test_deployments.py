import pytest
from conftest import PLATFORM_HEADERS, upload_supply_chain_evidence


def approve_release(client, headers, release):
    upload_supply_chain_evidence(client, headers, release)
    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    assert decision.status_code == 200, decision.text
    assert decision.json()["outcome"] == "approved"


def create_deployment(client, headers, release, **body):
    return client.post(
        f"/api/v1/releases/{release['id']}/deployments",
        headers=headers,
        json={"environment": "staging", **body},
    )


def test_only_approved_release_can_enter_delivery(client, headers, release):
    response = create_deployment(client, headers, release)

    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "release_not_approved",
        "message": "Only a current approved release can enter GitOps delivery.",
    }


def test_deployment_generates_digest_pinned_rolling_manifest(client, headers, release):
    approve_release(client, headers, release)

    response = create_deployment(client, headers, release, replicas=2)

    assert response.status_code == 201, response.text
    deployment = response.json()
    assert deployment["state"] == "pending"
    assert deployment["sync_status"] == "pending"
    assert deployment["health_status"] == "unknown"
    assert deployment["desired_digest"] == release["artifact_digest"]
    assert deployment["replicas_desired"] == 2
    manifest = deployment["desired_manifest"]
    assert manifest["kind"] == "Deployment"
    assert manifest["spec"]["strategy"]["type"] == "RollingUpdate"
    assert manifest["spec"]["strategy"]["rollingUpdate"] == {
        "maxUnavailable": 0,
        "maxSurge": 1,
    }
    image = manifest["spec"]["template"]["spec"]["containers"][0]["image"]
    assert image == f"verideploy-api@{release['artifact_digest']}"


def test_sync_and_runtime_verification_produce_healthy_delivery(client, headers, release):
    approve_release(client, headers, release)
    deployment = create_deployment(client, headers, release).json()

    synced = client.post(f"/api/v1/deployments/{deployment['id']}/sync", headers=headers)
    assert synced.status_code == 200, synced.text
    assert synced.json()["sync_status"] == "synced"
    assert synced.json()["state"] == "verifying"

    verified = client.post(
        f"/api/v1/deployments/{deployment['id']}/verify",
        headers=headers,
        json={
            "observed_digest": release["artifact_digest"],
            "checks": [
                {
                    "check_name": "rollout_complete",
                    "status": "pass",
                    "observed_value": "2/2",
                    "expected_value": "2/2",
                },
                {
                    "check_name": "readiness",
                    "status": "pass",
                    "observed_value": "ready",
                    "expected_value": "ready",
                },
                {
                    "check_name": "image_digest",
                    "status": "pass",
                    "observed_value": release["artifact_digest"],
                    "expected_value": release["artifact_digest"],
                },
                {
                    "check_name": "telemetry",
                    "status": "pass",
                    "observed_value": "scrape_ok",
                    "expected_value": "scrape_ok",
                },
            ],
        },
    )
    assert verified.status_code == 200, verified.text
    detail = verified.json()
    assert detail["state"] == "healthy"
    assert detail["health_status"] == "healthy"
    assert detail["replicas_ready"] == 1
    assert len(detail["verifications"]) == 4
    verifications = client.get(
        f"/api/v1/deployments/{deployment['id']}/verifications", headers=headers
    )
    assert verifications.status_code == 200
    assert len(verifications.json()) == 4

    release_detail = client.get(f"/api/v1/releases/{release['id']}", headers=headers).json()
    assert len(release_detail["deployments"]) == 1
    assert release_detail["deployments"][0]["id"] == deployment["id"]


def test_failed_runtime_check_is_retained_as_degraded_evidence(client, headers, release):
    approve_release(client, headers, release)
    deployment = create_deployment(client, headers, release).json()
    client.post(f"/api/v1/deployments/{deployment['id']}/sync", headers=headers)

    response = client.post(
        f"/api/v1/deployments/{deployment['id']}/verify",
        headers=headers,
        json={
            "observed_digest": f"sha256:{'f' * 64}",
            "checks": [
                {
                    "check_name": "readiness",
                    "status": "fail",
                    "observed_value": "0/1",
                    "expected_value": "1/1",
                }
            ],
        },
    )
    assert response.status_code == 200
    detail = response.json()
    assert detail["state"] == "degraded"
    assert detail["health_status"] == "degraded"
    assert detail["replicas_ready"] == 0
    assert {check["status"] for check in detail["verifications"]} == {"fail"}


def test_verification_requires_gitops_sync(client, headers, release):
    approve_release(client, headers, release)
    deployment = create_deployment(client, headers, release).json()

    response = client.post(
        f"/api/v1/deployments/{deployment['id']}/verify",
        headers=headers,
        json={
            "observed_digest": release["artifact_digest"],
            "checks": [
                {
                    "check_name": "readiness",
                    "status": "pass",
                    "observed_value": "ready",
                    "expected_value": "ready",
                }
            ],
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "deployment_not_synced"


def test_deployment_environment_is_unique_per_release(client, headers, release):
    approve_release(client, headers, release)
    assert create_deployment(client, headers, release).status_code == 201
    duplicate = create_deployment(client, headers, release)

    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "deployment_already_exists"


def test_deployment_is_tenant_isolated(client, headers, release):
    approve_release(client, headers, release)
    deployment = create_deployment(client, headers, release).json()
    beta = client.post(
        "/api/v1/tenants",
        headers=PLATFORM_HEADERS,
        json={"slug": "deploy-beta", "name": "Deploy Beta"},
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta-viewer", "X-Role": "viewer"}

    assert (
        client.get(f"/api/v1/deployments/{deployment['id']}", headers=beta_headers).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/deployments/{deployment['id']}/sync", headers=beta_headers
        ).status_code
        == 403
    )


@pytest.mark.parametrize("field", ["environment", "namespace"])
def test_deployment_names_are_validated(client, headers, release, field):
    approve_release(client, headers, release)
    body = {"environment": "staging", field: "NOT VALID"}
    response = create_deployment(client, headers, release, **body)

    assert response.status_code == 422
