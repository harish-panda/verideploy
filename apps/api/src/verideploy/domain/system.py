"""Platform operations status for super admins (ADR 0029).

Counts only: no tenant data leaves this view, so a platform admin can see how the platform is
doing without reading any organization's releases or audit history.
"""

from datetime import timedelta

from alembic.script import ScriptDirectory
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from verideploy.config import get_settings
from verideploy.domain.models import AuditEvent, MonitorTarget, ProcessHeartbeat, now
from verideploy.domain.monitoring import as_utc
from verideploy.jobs import queue_depth
from verideploy.migrations import alembic_config


def _age_seconds(value) -> float | None:
    return None if value is None else round((now() - as_utc(value)).total_seconds(), 1)


def system_status(session: Session) -> dict:
    settings = get_settings()
    revision = session.scalar(text("SELECT version_num FROM alembic_version"))
    head = ScriptDirectory.from_config(alembic_config()).get_current_head()
    queue = queue_depth(session)
    oldest_unsealed = session.scalar(
        select(func.min(AuditEvent.occurred_at)).where(AuditEvent.sequence.is_(None))
    )
    unsealed = session.scalar(
        select(func.count()).select_from(AuditEvent).where(AuditEvent.sequence.is_(None))
    )
    # A process that missed three cycles is treated as gone.
    alive_after = now() - timedelta(seconds=settings.monitoring_interval_seconds * 3)
    processes = [
        {
            "id": beat.id,
            "role": beat.role,
            "hostname": beat.hostname,
            "started_at": beat.started_at,
            "last_seen_at": beat.last_seen_at,
            "alive": as_utc(beat.last_seen_at) >= alive_after,
            "jobs_processed": beat.jobs_processed,
            "last_cycle_ms": beat.last_cycle_ms,
        }
        for beat in session.scalars(
            select(ProcessHeartbeat).order_by(ProcessHeartbeat.last_seen_at.desc()).limit(50)
        )
    ]
    last_collected = session.scalar(select(func.max(MonitorTarget.last_checked_at)))
    targets = session.scalar(select(func.count()).select_from(MonitorTarget))
    counts = queue["counts"]
    return {
        "database": {
            "dialect": session.get_bind().dialect.name,
            "revision": revision,
            "head_revision": head,
            "up_to_date": revision == head,
        },
        "jobs": {
            "dispatch": settings.job_dispatch,
            "queued": counts.get("queued", 0),
            "running": counts.get("running", 0),
            "succeeded": counts.get("succeeded", 0),
            "failed": counts.get("failed", 0),
            "oldest_queued_seconds": _age_seconds(queue["oldest_queued_at"]),
        },
        "audit": {
            "unsealed_events": int(unsealed or 0),
            "oldest_unsealed_seconds": _age_seconds(oldest_unsealed),
        },
        "monitoring": {
            "enabled": settings.monitoring_enabled,
            "targets": int(targets or 0),
            "last_collected_at": last_collected,
        },
        "background_enabled": settings.background_enabled,
        "processes": processes,
    }
