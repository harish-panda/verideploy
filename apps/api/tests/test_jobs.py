from conftest import PLATFORM_HEADERS
from test_release_flow import all_safe_evidence


def test_evaluation_job_completes_and_points_to_decision(client, headers, release):
    all_safe_evidence(client, headers, release["id"])

    accepted = client.post(
        f"/api/v1/releases/{release['id']}/evaluation-jobs",
        headers=headers,
    )
    assert accepted.status_code == 202
    job = client.get(f"/api/v1/jobs/{accepted.json()['id']}", headers=headers).json()

    assert job["status"] == "succeeded"
    assert job["attempts"] == 1
    assert job["result_id"]
    assert job["error_code"] is None
    actions = {
        event["action"] for event in client.get("/api/v1/audit-events", headers=headers).json()
    }
    assert {"evaluation.queued", "evaluation.job_succeeded", "release.evaluated"} <= actions


def test_background_job_is_tenant_isolated(client, headers, release):
    accepted = client.post(
        f"/api/v1/releases/{release['id']}/evaluation-jobs",
        headers=headers,
    ).json()
    beta = client.post(
        "/api/v1/tenants", headers=PLATFORM_HEADERS, json={"slug": "jobs-beta", "name": "Jobs Beta"}
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta", "X-Role": "viewer"}

    response = client.get(f"/api/v1/jobs/{accepted['id']}", headers=beta_headers)
    assert response.status_code == 404


def test_unknown_release_cannot_be_enqueued(client, headers):
    response = client.post("/api/v1/releases/unknown/evaluation-jobs", headers=headers)
    assert response.status_code == 404


def test_evaluation_job_records_safe_failure_code(client, headers, release, monkeypatch):
    def fail_evaluation(*_args, **_kwargs):
        raise RuntimeError("sensitive scanner detail must not be persisted")

    monkeypatch.setattr("verideploy.jobs.service.evaluate_release", fail_evaluation)
    accepted = client.post(
        f"/api/v1/releases/{release['id']}/evaluation-jobs",
        headers=headers,
    )
    job = client.get(f"/api/v1/jobs/{accepted.json()['id']}", headers=headers).json()

    assert accepted.status_code == 202
    assert job["status"] == "failed"
    assert job["attempts"] == 1
    assert job["error_code"] == "evaluation_failed"
    assert "sensitive" not in str(job)
