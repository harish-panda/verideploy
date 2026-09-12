from verideploy.api.dependencies import RequestIdentity
from verideploy.database import SessionLocal
from verideploy.domain import service
from verideploy.domain.enums import JobStatus
from verideploy.domain.models import BackgroundJob, now


def run_evaluation_job(job_id: str) -> None:
    """Execute one durable job; local and future queue adapters share this runner."""
    with SessionLocal() as session:
        job = session.get(BackgroundJob, job_id)
        if job is None or job.status != JobStatus.QUEUED.value:
            return
        job.status = JobStatus.RUNNING.value
        job.attempts += 1
        job.started_at = now()
        session.commit()
        identity = RequestIdentity(
            tenant_id=job.tenant_id,
            actor_id=job.actor_id,
            role="developer",
        )
        try:
            decision = service.evaluate_release(session, identity, job.target_id)
            job.status = JobStatus.SUCCEEDED.value
            job.result_id = decision.id
            job.error_code = None
            service.audit(
                session,
                identity,
                "evaluation.job_succeeded",
                job,
                {"decision_id": decision.id},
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
