"""Durable evaluation jobs: atomic claiming, recovery of stuck jobs and a queue drain (ADR 0029).

A job is claimed with one conditional UPDATE, so of several processes that race for it, only
one moves it from queued to running. Jobs left running by a crashed process are requeued once
their timeout passes, and fail after the last attempt. Evaluation is idempotent (an unchanged
evidence revision reuses its decision), so running a job again is safe.
"""

import logging
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from verideploy.api.dependencies import RequestIdentity
from verideploy.config import get_settings
from verideploy.database import SessionLocal, bind_tenant
from verideploy.domain import service
from verideploy.domain.enums import JobStatus
from verideploy.domain.models import BackgroundJob, now

logger = logging.getLogger("verideploy.jobs")


def claim_job(session: Session, job_id: str) -> bool:
    result = session.execute(
        update(BackgroundJob)
        .where(BackgroundJob.id == job_id, BackgroundJob.status == JobStatus.QUEUED.value)
        .values(
            status=JobStatus.RUNNING.value,
            attempts=BackgroundJob.attempts + 1,
            started_at=now(),
            finished_at=None,
        )
    )
    session.commit()
    return result.rowcount == 1


def run_evaluation_job(job_id: str) -> None:
    """Execute one job if this process wins its claim; local and worker dispatch share it."""
    with SessionLocal() as session:
        won = claim_job(session, job_id)
    if won:
        _execute(job_id)


def _execute(job_id: str) -> None:
    """Run a job this process has already claimed."""
    with SessionLocal() as session:
        job = session.get(BackgroundJob, job_id)
        identity = RequestIdentity(tenant_id=job.tenant_id, actor_id=job.actor_id, role="developer")
        bind_tenant(session, job.tenant_id)
        try:
            decision = service.evaluate_release(session, identity, job.target_id, authorize=False)
            job.status = JobStatus.SUCCEEDED.value
            job.result_id = decision.id
            job.error_code = None
            service.audit(
                session,
                identity,
                "evaluation.job_succeeded",
                job,
                {"decision_id": decision.id, "attempt": job.attempts},
            )
        except Exception:
            session.rollback()
            job = session.get(BackgroundJob, job_id)
            if job is None:
                return
            job.status = JobStatus.FAILED.value
            # Exception text can contain scanner output or secrets; persist only a stable code.
            job.error_code = "evaluation_failed"
            service.audit(session, identity, "evaluation.job_failed", job)
        job.finished_at = now()
        session.commit()


def recover_stuck_jobs(session: Session) -> int:
    """Requeue jobs whose process died mid-run, or fail them after the last attempt."""
    settings = get_settings()
    cutoff = now() - timedelta(seconds=settings.job_timeout_seconds)
    stuck = list(
        session.scalars(
            select(BackgroundJob).where(
                BackgroundJob.status == JobStatus.RUNNING.value,
                BackgroundJob.started_at < cutoff,
            )
        )
    )
    for job in stuck:
        bind_tenant(session, job.tenant_id)
        exhausted = job.attempts >= settings.job_max_attempts
        job.status = JobStatus.FAILED.value if exhausted else JobStatus.QUEUED.value
        job.error_code = "timed_out" if exhausted else None
        job.finished_at = now() if exhausted else None
        identity = RequestIdentity(tenant_id=job.tenant_id, actor_id="system:worker", role="system")
        service.audit(
            session,
            identity,
            "evaluation.job_failed" if exhausted else "evaluation.job_requeued",
            job,
            {"attempts": job.attempts, "reason": "timed_out"},
            outcome="failure",
        )
        session.commit()
    return len(stuck)


def run_pending_jobs(limit: int = 20) -> int:
    """Claim and run up to ``limit`` queued jobs, oldest first; return how many ran here."""
    with SessionLocal() as session:
        queued = list(
            session.scalars(
                select(BackgroundJob.id)
                .where(BackgroundJob.status == JobStatus.QUEUED.value)
                .order_by(BackgroundJob.created_at)
                .limit(limit)
            )
        )
    ran = 0
    for job_id in queued:
        with SessionLocal() as session:
            won = claim_job(session, job_id)
        if won:
            _execute(job_id)
            ran += 1
    return ran


def queue_depth(session: Session) -> dict:
    """Queue counts and the age of the oldest queued job, across every organization."""
    counts = dict(
        session.execute(
            select(BackgroundJob.status, func.count()).group_by(BackgroundJob.status)
        ).all()
    )
    oldest = session.scalar(
        select(func.min(BackgroundJob.created_at)).where(
            BackgroundJob.status == JobStatus.QUEUED.value
        )
    )
    return {"counts": counts, "oldest_queued_at": oldest}
