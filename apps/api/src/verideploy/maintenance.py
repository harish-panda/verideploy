"""The background maintenance cycle shared by the API and the worker (ADR 0029).

One cycle recovers stuck jobs, runs queued jobs, seals audit chains, optionally collects
monitoring data and records a heartbeat. Each step fails independently, so a broken monitoring
target never stops audit sealing or job processing.
"""

import logging
import os
import socket
import time

from sqlalchemy.orm import Session

from verideploy.database import SessionLocal
from verideploy.domain.governance import seal_all
from verideploy.domain.models import ProcessHeartbeat, now
from verideploy.jobs import recover_stuck_jobs, run_pending_jobs
from verideploy.monitoring_collector import collect_once

logger = logging.getLogger("verideploy.maintenance")
PROCESS_STARTED = now()


def process_id(role: str) -> str:
    return f"{role}@{socket.gethostname()}:{os.getpid()}"


def heartbeat(session: Session, role: str, *, jobs: int, cycle_ms: float) -> None:
    key = process_id(role)
    beat = session.get(ProcessHeartbeat, key)
    if beat is None:
        beat = ProcessHeartbeat(
            id=key,
            role=role,
            hostname=socket.gethostname(),
            started_at=PROCESS_STARTED,
            jobs_processed=0,
        )
        session.add(beat)
    beat.last_seen_at = now()
    beat.jobs_processed = (beat.jobs_processed or 0) + jobs
    beat.last_cycle_ms = round(cycle_ms, 1)
    session.commit()


def _step(name: str, work, default=0):
    try:
        return work()
    except Exception:
        logger.exception("%s failed", name)
        return default


def _with_session(work):
    def run():
        with SessionLocal() as session:
            return work(session)

    return run


def run_jobs_once() -> int:
    """The fast path the worker polls: recover stuck jobs, then run what is queued."""
    _step("Job recovery", _with_session(recover_stuck_jobs))
    return _step("Job processing", run_pending_jobs)


def run_cycle(role: str, *, collect: bool, jobs: bool = True) -> dict:
    started = time.perf_counter()
    ran = run_jobs_once() if jobs else 0
    sealed = _step("Audit sealing", _with_session(seal_all))
    collected = _step("Monitoring collection", collect_once) if collect else 0
    elapsed = (time.perf_counter() - started) * 1000
    _step(
        "Heartbeat",
        _with_session(lambda session: heartbeat(session, role, jobs=ran, cycle_ms=elapsed)),
    )
    return {"jobs": ran, "sealed": sealed, "collected": collected, "cycle_ms": round(elapsed, 1)}
