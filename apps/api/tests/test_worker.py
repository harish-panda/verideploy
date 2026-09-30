"""The separate worker, atomic job claims, stuck-job recovery and operations status (ADR 0029)."""

from datetime import timedelta

import pytest
from conftest import PLATFORM_HEADERS
from sqlalchemy import text
from test_release_flow import all_safe_evidence
from verideploy import jobs, maintenance, worker
from verideploy.config import get_settings
from verideploy.database import SessionLocal, engine
from verideploy.domain.models import BackgroundJob, ProcessHeartbeat, now


@pytest.fixture
def worker_dispatch(monkeypatch):
    monkeypatch.setattr(get_settings(), "job_dispatch", "worker")


def enqueue(client, headers, release):
    response = client.post(f"/api/v1/releases/{release['id']}/evaluation-jobs", headers=headers)
    assert response.status_code == 202
    return response.json()["id"]


def job_status(client, headers, job_id):
    return client.get(f"/api/v1/jobs/{job_id}", headers=headers).json()


def test_with_a_worker_the_api_only_queues_jobs(client, headers, release, worker_dispatch):
    all_safe_evidence(client, headers, release["id"])
    job_id = enqueue(client, headers, release)
    assert job_status(client, headers, job_id)["status"] == "queued"

    assert jobs.run_pending_jobs() == 1
    done = job_status(client, headers, job_id)
    assert (done["status"], done["attempts"]) == ("succeeded", 1)
    assert done["result_id"]
    assert jobs.run_pending_jobs() == 0


def test_only_one_process_can_claim_a_job(client, headers, release, worker_dispatch):
    job_id = enqueue(client, headers, release)
    with SessionLocal() as first, SessionLocal() as second:
        assert jobs.claim_job(first, job_id) is True
        assert jobs.claim_job(second, job_id) is False
    assert job_status(client, headers, job_id)["attempts"] == 1


def stall(job_id, attempts, minutes=10):
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE background_jobs SET status = 'running', attempts = :attempts, "
                "started_at = :started WHERE id = :id"
            ),
            {"attempts": attempts, "started": now() - timedelta(minutes=minutes), "id": job_id},
        )


def test_stuck_jobs_are_retried_then_failed(client, headers, release, worker_dispatch):
    all_safe_evidence(client, headers, release["id"])
    job_id = enqueue(client, headers, release)
    stall(job_id, attempts=1)
    with SessionLocal() as session:
        assert jobs.recover_stuck_jobs(session) == 1
    assert job_status(client, headers, job_id)["status"] == "queued"
    # The retry succeeds, because evaluation is idempotent.
    assert jobs.run_pending_jobs() == 1
    assert job_status(client, headers, job_id)["status"] == "succeeded"

    second = enqueue(client, headers, release)
    stall(second, attempts=get_settings().job_max_attempts)
    with SessionLocal() as session:
        jobs.recover_stuck_jobs(session)
    failed = job_status(client, headers, second)
    assert (failed["status"], failed["error_code"]) == ("failed", "timed_out")
    actions = {
        event["action"] for event in client.get("/api/v1/audit-events", headers=headers).json()
    }
    assert {"evaluation.job_requeued", "evaluation.job_failed"} <= actions


def test_a_recent_running_job_is_left_alone(client, headers, release, worker_dispatch):
    job_id = enqueue(client, headers, release)
    stall(job_id, attempts=1, minutes=1)
    with SessionLocal() as session:
        assert jobs.recover_stuck_jobs(session) == 0
    assert job_status(client, headers, job_id)["status"] == "running"


def test_a_maintenance_cycle_runs_every_step_and_records_a_heartbeat(
    client, headers, release, worker_dispatch
):
    all_safe_evidence(client, headers, release["id"])
    enqueue(client, headers, release)
    result = maintenance.run_cycle("worker", collect=False)
    assert result["jobs"] == 1 and result["sealed"] > 0
    with SessionLocal() as session:
        beat = session.get(ProcessHeartbeat, maintenance.process_id("worker"))
        assert beat.role == "worker" and beat.jobs_processed == 1


def test_one_failing_step_does_not_stop_the_others(client, headers, release, monkeypatch):
    def broken():
        raise RuntimeError("monitoring backend down")

    monkeypatch.setattr(maintenance, "collect_once", broken)
    result = maintenance.run_cycle("api", collect=True)
    assert result["collected"] == 0 and result["sealed"] > 0
    with SessionLocal() as session:
        assert session.get(ProcessHeartbeat, maintenance.process_id("api")) is not None


def test_system_status_is_for_super_admins(client, headers, release, worker_dispatch):
    enqueue(client, headers, release)
    maintenance.run_cycle("worker", collect=False, jobs=False)
    assert (
        client.get(
            "/api/v1/system/status", headers={**headers, "X-Role": "tenant_admin"}
        ).status_code
        == 403
    )
    status = client.get("/api/v1/system/status", headers=PLATFORM_HEADERS).json()
    assert status["database"]["up_to_date"] is True
    assert status["database"]["revision"] == "0013_worker_and_heartbeats"
    assert status["jobs"]["dispatch"] == "worker"
    assert status["jobs"]["queued"] == 1 and status["jobs"]["oldest_queued_seconds"] >= 0
    assert status["audit"]["unsealed_events"] == 0
    worker_row = next(item for item in status["processes"] if item["role"] == "worker")
    assert worker_row["alive"] is True


def test_metrics_expose_queue_and_sealing_gauges(client, headers, release, worker_dispatch):
    enqueue(client, headers, release)
    body = client.get("/metrics").text
    assert 'verideploy_jobs{status="queued"} 1' in body
    assert "verideploy_audit_unsealed_events" in body


def test_worker_process_runs_a_cycle_and_stops(
    client, headers, release, worker_dispatch, monkeypatch
):
    all_safe_evidence(client, headers, release["id"])
    job_id = enqueue(client, headers, release)
    monkeypatch.setattr(get_settings(), "worker_poll_seconds", 0)
    assert worker.main(max_cycles=1) == 0
    assert job_status(client, headers, job_id)["status"] == "succeeded"
    stopper = worker.Stopper()
    stopper.stop(15, None)
    assert stopper.stopping is True
    with SessionLocal() as session:
        assert session.get(BackgroundJob, job_id).finished_at is not None
