import pytest
from conftest import PLATFORM_HEADERS, upload_supply_chain_evidence

STABLE_DIGEST = f"sha256:{'a' * 64}"


def approve_release(client, headers, release):
    upload_supply_chain_evidence(client, headers, release)
    response = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["outcome"] == "approved"


def verified_deployment(client, headers, release, *, strategy="canary", environment="staging"):
    response = client.post(
        f"/api/v1/releases/{release['id']}/deployments",
        headers=headers,
        json={"environment": environment, "strategy": strategy, "replicas": 2},
    )
    assert response.status_code == 201, response.text
    deployment = response.json()
    assert (
        client.post(f"/api/v1/deployments/{deployment['id']}/sync", headers=headers).status_code
        == 200
    )
    response = client.post(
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
            ],
        },
    )
    assert response.status_code == 200, response.text
    return deployment


def start_rollout(client, headers, deployment, **body):
    response = client.post(
        f"/api/v1/deployments/{deployment['id']}/rollouts",
        headers=headers,
        json={"stable_digest": STABLE_DIGEST, **body},
    )
    assert response.status_code == 201, response.text
    return response.json()


def analyze(client, headers, rollout, **metrics):
    return client.post(
        f"/api/v1/rollouts/{rollout['id']}/analyses",
        headers=headers,
        json={
            "source": "prometheus-local",
            "error_rate_percent": 0.2,
            "p95_latency_ms": 180,
            "availability_percent": 99.95,
            "sample_count": 500,
            **metrics,
        },
    )


def test_progressive_manifests_define_canary_and_blue_green(client, headers, release):
    approve_release(client, headers, release)

    canary = verified_deployment(client, headers, release)
    canary_manifest = canary["desired_manifest"]
    assert canary_manifest["apiVersion"] == "argoproj.io/v1alpha1"
    assert canary_manifest["kind"] == "Rollout"
    assert canary_manifest["spec"]["strategy"]["canary"]["steps"][0] == {"setWeight": 10}
    assert canary_manifest["spec"]["rollbackWindow"] == {"revisions": 3}

    blue_green = verified_deployment(
        client, headers, release, strategy="blue_green", environment="production"
    )
    blue_green_strategy = blue_green["desired_manifest"]["spec"]["strategy"]["blueGreen"]
    assert blue_green_strategy["autoPromotionEnabled"] is False
    assert blue_green_strategy["activeService"].endswith("-active")
    assert blue_green_strategy["previewService"].endswith("-preview")


def test_safe_canary_is_promoted_with_complete_evidence(client, headers, release):
    approve_release(client, headers, release)
    deployment = verified_deployment(client, headers, release)
    rollout = start_rollout(client, headers, deployment)

    assert rollout["state"] == "progressing"
    assert rollout["traffic_weight"] == 10
    response = analyze(client, headers, rollout)

    assert response.status_code == 200, response.text
    detail = response.json()
    assert detail["state"] == "promoted"
    assert detail["traffic_weight"] == 100
    assert detail["last_decision"] == "promote"
    assert detail["analyses"][0]["passed"] is True
    assert [event["action"] for event in detail["events"]] == ["started", "analysis_passed"]
    release_detail = client.get(f"/api/v1/releases/{release['id']}", headers=headers).json()
    assert release_detail["rollouts"][0]["id"] == rollout["id"]


def test_unhealthy_canary_is_aborted_and_can_be_rolled_back(client, headers, release):
    approve_release(client, headers, release)
    deployment = verified_deployment(client, headers, release)
    rollout = start_rollout(client, headers, deployment)

    response = analyze(
        client,
        headers,
        rollout,
        error_rate_percent=8.0,
        p95_latency_ms=1200,
        availability_percent=93,
        sample_count=40,
    )
    detail = response.json()
    assert detail["state"] == "aborted"
    assert detail["traffic_weight"] == 0
    assert detail["analyses"][0]["failed_checks"] == [
        "error_rate",
        "p95_latency",
        "availability",
        "sample_count",
    ]

    response = client.post(
        f"/api/v1/rollouts/{rollout['id']}/actions",
        headers=headers,
        json={"action": "rollback", "reason": "Restore the last known good digest."},
    )
    assert response.status_code == 200, response.text
    rolled_back = response.json()
    assert rolled_back["state"] == "rolled_back"
    assert rolled_back["events"][-1]["action"] == "rollback"
    deployment_detail = client.get(
        f"/api/v1/deployments/{deployment['id']}", headers=headers
    ).json()
    assert deployment_detail["state"] == "rolled_back"
    assert deployment_detail["observed_digest"] == STABLE_DIGEST


def test_manual_approval_requires_approver_and_separate_actor(client, headers, release):
    approve_release(client, headers, release)
    deployment = verified_deployment(
        client, headers, release, strategy="blue_green", environment="production"
    )
    rollout = start_rollout(
        client,
        headers,
        deployment,
        auto_promote=False,
        requires_manual_approval=True,
    )
    awaiting = analyze(client, headers, rollout).json()
    assert awaiting["state"] == "awaiting_approval"
    assert awaiting["traffic_weight"] == 0

    developer = client.post(
        f"/api/v1/rollouts/{rollout['id']}/approve",
        headers=headers,
        json={"reason": "Production checks passed."},
    )
    assert developer.status_code == 403
    same_actor = client.post(
        f"/api/v1/rollouts/{rollout['id']}/approve",
        headers={**headers, "X-Role": "approver"},
        json={"reason": "Production checks passed."},
    )
    assert same_actor.status_code == 409
    assert same_actor.json()["detail"]["code"] == "separation_of_duties_required"

    approver_headers = {**headers, "X-Actor-ID": "release-approver", "X-Role": "approver"}
    promoted = client.post(
        f"/api/v1/rollouts/{rollout['id']}/approve",
        headers=approver_headers,
        json={"reason": "Production SLO evidence reviewed and accepted."},
    )
    assert promoted.status_code == 200, promoted.text
    assert promoted.json()["state"] == "promoted"
    assert promoted.json()["approved_by"] == "release-approver"


def test_operator_can_pause_resume_and_abort(client, headers, release):
    approve_release(client, headers, release)
    rollout = start_rollout(client, headers, verified_deployment(client, headers, release))

    for action, expected in (
        ("pause", "paused"),
        ("resume", "progressing"),
        ("abort", "aborted"),
    ):
        response = client.post(
            f"/api/v1/rollouts/{rollout['id']}/actions",
            headers=headers,
            json={"action": action, "reason": f"Operator requested {action} for demo proof."},
        )
        assert response.status_code == 200, response.text
        assert response.json()["state"] == expected

    invalid = client.post(
        f"/api/v1/rollouts/{rollout['id']}/actions",
        headers=headers,
        json={"action": "resume", "reason": "Cannot resume an aborted rollout."},
    )
    assert invalid.status_code == 409
    assert invalid.json()["detail"]["code"] == "invalid_rollout_transition"


def test_rolling_deployment_cannot_start_progressive_rollout(client, headers, release):
    approve_release(client, headers, release)
    deployment = verified_deployment(client, headers, release, strategy="rolling")

    response = client.post(
        f"/api/v1/deployments/{deployment['id']}/rollouts",
        headers=headers,
        json={"stable_digest": STABLE_DIGEST},
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "progressive_strategy_required"


def test_stable_and_candidate_digests_must_differ(client, headers, release):
    approve_release(client, headers, release)
    deployment = verified_deployment(client, headers, release)

    response = client.post(
        f"/api/v1/deployments/{deployment['id']}/rollouts",
        headers=headers,
        json={"stable_digest": release["artifact_digest"]},
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "stable_candidate_digest_match"


def test_stale_release_decision_cannot_start_rollout(client, headers, release):
    approve_release(client, headers, release)
    deployment = verified_deployment(client, headers, release)
    upload_supply_chain_evidence(client, headers, release)

    response = client.post(
        f"/api/v1/deployments/{deployment['id']}/rollouts",
        headers=headers,
        json={"stable_digest": STABLE_DIGEST},
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "release_not_approved"


def test_rollout_is_tenant_isolated(client, headers, release):
    approve_release(client, headers, release)
    rollout = start_rollout(client, headers, verified_deployment(client, headers, release))
    beta = client.post(
        "/api/v1/tenants",
        headers=PLATFORM_HEADERS,
        json={"slug": "rollout-beta", "name": "Rollout Beta"},
    ).json()
    beta_headers = {
        "X-Tenant-ID": beta["id"],
        "X-Actor-ID": "beta-viewer",
        "X-Role": "viewer",
    }

    response = client.get(f"/api/v1/rollouts/{rollout['id']}", headers=beta_headers)
    assert response.status_code == 404


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("error_rate_percent", -1),
        ("p95_latency_ms", -1),
        ("availability_percent", 101),
        ("sample_count", -1),
    ],
)
def test_invalid_runtime_metrics_are_rejected(client, headers, release, field, value):
    approve_release(client, headers, release)
    rollout = start_rollout(client, headers, verified_deployment(client, headers, release))

    response = analyze(client, headers, rollout, **{field: value})

    assert response.status_code == 422
