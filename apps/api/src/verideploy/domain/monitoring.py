"""Release-aware service monitoring: rollups, service-level objectives and alerts (ADR 0026).

Telemetry arrives three ways: the collector probes health URLs, it scrapes Prometheus-format
``/metrics`` endpoints, and services or pipelines push intervals through the API. All three
merge into one row per workload per minute. Latency is kept as histogram bucket counts, so
minutes merge exactly into any window and percentiles are estimated the way Prometheus's
``histogram_quantile`` does.

Every evaluation compares the last five minutes against the workload's objectives. A breach
opens one alert per objective. If the service was deployed shortly before, the alert names
that release and recommends rolling it back, because the decision to release is what
VeriDeploy owns.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.config import get_settings
from verideploy.database import bind_tenant
from verideploy.domain import service
from verideploy.domain.models import (
    Deployment,
    MetricPoint,
    MonitorAlert,
    MonitorTarget,
    Project,
    Release,
    Team,
    Workload,
    now,
)
from verideploy.observability.http_metrics import BUCKET_COUNT, LATENCY_BOUNDS_MS, bucket_index
from verideploy.schemas import MetricBatchCreate, MonitoringWindow, MonitorTargetUpdate

MINUTE = timedelta(minutes=1)
ALERT_WINDOW_MINUTES = 5
# A breach this soon after a deployment is attributed to that release.
RELEASE_SUSPECT_WINDOW = timedelta(minutes=30)
# Latency and error-rate objectives are not judged on fewer requests than this.
MIN_REQUESTS = 20
NO_DATA_AFTER = timedelta(minutes=10)
SLO_WINDOW_DAYS = 7
SYSTEM_ACTOR = "system:monitor"
WINDOWS: dict[str, tuple[timedelta, int]] = {
    "1h": (timedelta(hours=1), 60),
    "6h": (timedelta(hours=6), 300),
    "24h": (timedelta(hours=24), 900),
    "7d": (timedelta(days=7), 7200),
}
OPEN_STATES = ("open", "acknowledged")


def as_utc(value: datetime) -> datetime:
    # SQLite returns naive datetimes even for timezone-aware columns.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def minute_floor(value: datetime) -> datetime:
    return as_utc(value).replace(second=0, microsecond=0)


def latency_quantile(buckets: list[int], quantile: float) -> float | None:
    """Estimate a latency percentile by linear interpolation inside its bucket."""
    total = sum(buckets)
    if total == 0:
        return None
    rank = quantile * total
    cumulative = 0
    lower = 0.0
    for index, count in enumerate(buckets):
        upper = LATENCY_BOUNDS_MS[index] if index < len(LATENCY_BOUNDS_MS) else None
        if count and cumulative + count >= rank:
            if upper is None:
                # Beyond the largest bound the true value is unknown; report the bound.
                return float(LATENCY_BOUNDS_MS[-1])
            return round(lower + (upper - lower) * (rank - cumulative) / count, 1)
        cumulative += count
        if upper is not None:
            lower = float(upper)
    return float(LATENCY_BOUNDS_MS[-1])


@dataclass
class Rollup:
    requests: int = 0
    errors: int = 0
    buckets: list[int] = field(default_factory=lambda: [0] * BUCKET_COUNT)
    probes: int = 0
    probe_failures: int = 0
    probe_latency_sum_ms: float = 0.0
    cpu: list[float] = field(default_factory=list)
    memory: list[float] = field(default_factory=list)
    minutes: int = 0

    def add(self, point: MetricPoint) -> None:
        self.minutes += 1
        self.requests += point.request_count
        self.errors += point.error_count
        for index, count in enumerate(point.latency_buckets or []):
            self.buckets[index] += count
        self.probes += point.probe_count
        self.probe_failures += point.probe_failures
        self.probe_latency_sum_ms += point.probe_latency_sum_ms
        if point.cpu_percent is not None:
            self.cpu.append(point.cpu_percent)
        if point.memory_mb is not None:
            self.memory.append(point.memory_mb)

    @property
    def availability_percent(self) -> float | None:
        # Health probes are the direct availability signal; request success is the fallback.
        if self.probes:
            return round(100 * (self.probes - self.probe_failures) / self.probes, 3)
        if self.requests:
            return round(100 * (self.requests - self.errors) / self.requests, 3)
        return None

    @property
    def error_rate_percent(self) -> float | None:
        return round(100 * self.errors / self.requests, 3) if self.requests else None

    @property
    def p95_latency_ms(self) -> float | None:
        return latency_quantile(self.buckets, 0.95)

    @property
    def probe_latency_ms(self) -> float | None:
        return round(self.probe_latency_sum_ms / self.probes, 1) if self.probes else None

    @property
    def cpu_percent(self) -> float | None:
        return round(sum(self.cpu) / len(self.cpu), 2) if self.cpu else None

    @property
    def memory_mb(self) -> float | None:
        return round(sum(self.memory) / len(self.memory), 1) if self.memory else None

    def summary(self) -> dict:
        # Rates use the minutes that have data, so a service monitored for five minutes is
        # not reported as idle for the other fifty-five.
        minutes = max(self.minutes, 1)
        return {
            "availability_percent": self.availability_percent,
            "p95_latency_ms": self.p95_latency_ms,
            "error_rate_percent": self.error_rate_percent,
            "requests_per_minute": round(self.requests / minutes, 2),
            "probe_latency_ms": self.probe_latency_ms,
            "cpu_percent": self.cpu_percent,
            "memory_mb": self.memory_mb,
        }


# ---------- Writing telemetry ----------


def _metric_point(
    session: Session, tenant_id: str, workload_id: str, bucket_start: datetime
) -> MetricPoint:
    query = select(MetricPoint).where(
        MetricPoint.tenant_id == tenant_id,
        MetricPoint.workload_id == workload_id,
        MetricPoint.bucket_start == bucket_start,
    )
    point = session.scalar(query)
    if point is not None:
        return point
    point = MetricPoint(
        tenant_id=tenant_id,
        workload_id=workload_id,
        bucket_start=bucket_start,
        request_count=0,
        error_count=0,
        latency_buckets=[0] * BUCKET_COUNT,
        latency_sum_ms=0.0,
        probe_count=0,
        probe_failures=0,
        probe_latency_sum_ms=0.0,
    )
    try:
        # A savepoint lets a concurrent writer that created the same minute win cleanly.
        with session.begin_nested():
            session.add(point)
    except IntegrityError:
        point = session.scalar(query)
    return point


def record(
    session: Session,
    tenant_id: str,
    workload_id: str,
    at: datetime,
    *,
    requests: int = 0,
    errors: int = 0,
    buckets: list[int] | None = None,
    latency_sum_ms: float = 0.0,
    probes: int = 0,
    probe_failures: int = 0,
    probe_latency_sum_ms: float = 0.0,
    cpu_percent: float | None = None,
    memory_mb: float | None = None,
) -> None:
    point = _metric_point(session, tenant_id, workload_id, minute_floor(at))
    point.request_count += requests
    point.error_count += errors
    if buckets:
        current = point.latency_buckets or [0] * BUCKET_COUNT
        # Reassign rather than mutate so SQLAlchemy notices the JSON change.
        point.latency_buckets = [a + b for a, b in zip(current, buckets, strict=True)]
    point.latency_sum_ms += latency_sum_ms
    point.probe_count += probes
    point.probe_failures += probe_failures
    point.probe_latency_sum_ms += probe_latency_sum_ms
    # Gauges: the newest reading in a minute wins.
    if cpu_percent is not None:
        point.cpu_percent = cpu_percent
    if memory_mb is not None:
        point.memory_mb = memory_mb
    point.updated_at = now()


def buckets_from_samples(samples: list[float], request_count: int) -> list[int]:
    """Scale a latency sample to the interval's request count, keeping bucket totals exact."""
    counts = [0] * BUCKET_COUNT
    for sample in samples:
        counts[bucket_index(sample)] += 1
    if not samples or request_count == len(samples):
        return counts
    scaled = [int(count * request_count / len(samples)) for count in counts]
    # Give rounding leftovers to the largest buckets so the sum matches request_count.
    remainder = request_count - sum(scaled)
    for index in sorted(range(BUCKET_COUNT), key=lambda item: -counts[item])[:remainder]:
        scaled[index] += 1
    return scaled


# ---------- Targets ----------


def validate_monitor_url(url: str | None) -> str | None:
    if url is None or not url.strip():
        return None
    url = url.strip()
    parts = urlsplit(url)
    problem = None
    if parts.scheme not in ("http", "https") or not parts.hostname:
        problem = "Monitoring URLs must be absolute http or https URLs."
    elif parts.username or parts.password:
        problem = "Monitoring URLs must not embed credentials."
    elif not get_settings().monitoring_host_allowed(parts.hostname):
        problem = (
            f"The host '{parts.hostname}' is not in VERIDEPLOY_MONITORING_ALLOWED_HOSTS. "
            "Ask a platform operator to allow it."
        )
    if problem:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            {"code": "monitor_url_not_allowed", "message": problem},
        )
    return url


def get_target(session: Session, tenant_id: str, workload_id: str) -> MonitorTarget | None:
    return session.scalar(
        select(MonitorTarget).where(
            MonitorTarget.tenant_id == tenant_id, MonitorTarget.workload_id == workload_id
        )
    )


def ensure_target(session: Session, tenant_id: str, workload_id: str, actor: str) -> MonitorTarget:
    target = get_target(session, tenant_id, workload_id)
    if target is None:
        target = MonitorTarget(
            tenant_id=tenant_id,
            workload_id=workload_id,
            enabled=True,
            slo_availability_percent=99.5,
            slo_p95_latency_ms=500,
            slo_error_rate_percent=1.0,
            last_status="unknown",
            scrape_state={},
            updated_by=actor,
        )
        session.add(target)
        session.flush()
    return target


def configure_target(
    session: Session, identity: RequestIdentity, workload_id: str, data: MonitorTargetUpdate
) -> MonitorTarget:
    workload = service.get_workload(session, identity, workload_id)
    service.authorize_workload_change(session, identity, workload)
    health_url = validate_monitor_url(data.health_url)
    metrics_url = validate_monitor_url(data.metrics_url)
    target = ensure_target(session, identity.tenant_id, workload.id, identity.actor_id)
    if target.metrics_url != metrics_url:
        # A different endpoint has unrelated counters; start its deltas from scratch.
        target.scrape_state = {}
    target.health_url = health_url
    target.metrics_url = metrics_url
    target.enabled = data.enabled
    target.slo_availability_percent = data.slo_availability_percent
    target.slo_p95_latency_ms = data.slo_p95_latency_ms
    target.slo_error_rate_percent = data.slo_error_rate_percent
    target.updated_by = identity.actor_id
    target.updated_at = now()
    service.audit(
        session,
        identity,
        "monitoring.target_updated",
        target,
        {"workload_id": workload.id, **data.model_dump(mode="json")},
    )
    session.commit()
    session.refresh(target)
    return target


def ingest_metrics(
    session: Session, identity: RequestIdentity, workload_id: str, data: MetricBatchCreate
) -> dict:
    workload = service.get_workload(session, identity, workload_id)
    service.authorize_workload_change(session, identity, workload)
    current = now()
    for point in data.points:
        at = as_utc(point.at)
        if at < current - timedelta(hours=24) or at > current + MINUTE:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                {
                    "code": "metric_out_of_range",
                    "message": "Metric points must fall within the last 24 hours.",
                },
            )
    ensure_target(session, identity.tenant_id, workload.id, identity.actor_id)
    for point in data.points:
        buckets = point.latency_buckets
        if buckets is None and point.latency_samples_ms:
            buckets = buckets_from_samples(point.latency_samples_ms, point.request_count)
        probe_latency = (point.probe_latency_ms or 0.0) * point.probe_count
        record(
            session,
            identity.tenant_id,
            workload.id,
            point.at,
            requests=point.request_count,
            errors=point.error_count,
            buckets=buckets,
            probes=point.probe_count,
            probe_failures=point.probe_failures,
            probe_latency_sum_ms=probe_latency,
            cpu_percent=point.cpu_percent,
            memory_mb=point.memory_mb,
        )
    session.flush()
    opened = evaluate_workload(session, identity.tenant_id, workload.id, current)
    session.commit()
    return {"accepted": len(data.points), "opened_alerts": [alert_read(a) for a in opened]}


# ---------- Objectives and alerts ----------


def _points(
    session: Session, tenant_id: str, since: datetime, workload_id: str | None = None
) -> list[MetricPoint]:
    query = select(MetricPoint).where(
        MetricPoint.tenant_id == tenant_id, MetricPoint.bucket_start >= since
    )
    if workload_id is not None:
        query = query.where(MetricPoint.workload_id == workload_id)
    return list(session.scalars(query.order_by(MetricPoint.bucket_start)))


def latest_deployment(session: Session, tenant_id: str, workload_id: str):
    return session.execute(
        select(Deployment, Release)
        .join(Release, Release.id == Deployment.release_id)
        .where(
            Deployment.tenant_id == tenant_id,
            Release.tenant_id == tenant_id,
            Release.workload_id == workload_id,
        )
        .order_by(Deployment.created_at.desc())
        .limit(1)
    ).first()


def _system_identity(tenant_id: str) -> RequestIdentity:
    return RequestIdentity(tenant_id=tenant_id, actor_id=SYSTEM_ACTOR, role="system")


def _describe(kind: str, observed: float, threshold: float) -> str:
    return {
        "availability": f"Availability {observed:.2f}% is below the {threshold:g}% objective.",
        "latency": f"p95 latency {observed:.0f} ms is above the {threshold:g} ms objective.",
        "error_rate": f"Error rate {observed:.2f}% is above the {threshold:g}% objective.",
    }[kind]


def evaluate_workload(
    session: Session, tenant_id: str, workload_id: str, at: datetime
) -> list[MonitorAlert]:
    """Open, update or resolve alerts from the last five minutes; return newly opened ones."""
    bind_tenant(session, tenant_id)
    target = get_target(session, tenant_id, workload_id)
    if target is None or not target.enabled:
        return []
    window = Rollup()
    since = minute_floor(at) - (ALERT_WINDOW_MINUTES - 1) * MINUTE
    for point in _points(session, tenant_id, since, workload_id):
        window.add(point)

    checks: list[tuple[str, bool, float, float, bool]] = []
    availability = window.availability_percent
    if availability is not None and (window.probes >= 2 or window.requests >= MIN_REQUESTS):
        goal = target.slo_availability_percent
        checks.append(
            ("availability", availability < goal, availability, goal, availability < goal - 5)
        )
    if window.requests >= MIN_REQUESTS:
        p95 = window.p95_latency_ms
        if p95 is not None:
            goal = float(target.slo_p95_latency_ms)
            checks.append(("latency", p95 > goal, p95, goal, p95 > 2 * goal))
        error_rate = window.error_rate_percent or 0.0
        goal = target.slo_error_rate_percent
        checks.append(("error_rate", error_rate > goal, error_rate, goal, error_rate > 5 * goal))

    open_alerts = {
        alert.kind: alert
        for alert in session.scalars(
            select(MonitorAlert).where(
                MonitorAlert.tenant_id == tenant_id,
                MonitorAlert.workload_id == workload_id,
                MonitorAlert.state.in_(OPEN_STATES),
            )
        )
    }
    identity = _system_identity(tenant_id)
    opened: list[MonitorAlert] = []
    for kind, breached, observed, threshold, critical in checks:
        existing = open_alerts.get(kind)
        if breached and existing is None:
            alert = _open_alert(session, tenant_id, workload_id, kind, observed, threshold, at)
            alert.severity = "critical" if critical else "warning"
            session.add(alert)
            session.flush()
            service.audit(
                session,
                identity,
                "monitoring.alert_opened",
                alert,
                {
                    "workload_id": workload_id,
                    "kind": kind,
                    "observed": observed,
                    "threshold": threshold,
                    "release_id": alert.release_id,
                    "rollback_recommended": alert.rollback_recommended,
                },
                outcome="failure",
            )
            opened.append(alert)
        elif breached and existing is not None:
            existing.observed_value = observed
            if critical:
                existing.severity = "critical"
        elif existing is not None:
            existing.state = "resolved"
            existing.resolved_at = at
            service.audit(
                session,
                identity,
                "monitoring.alert_resolved",
                existing,
                {"workload_id": workload_id, "kind": kind, "observed": observed},
            )
    return opened


def _open_alert(
    session: Session,
    tenant_id: str,
    workload_id: str,
    kind: str,
    observed: float,
    threshold: float,
    at: datetime,
) -> MonitorAlert:
    summary = _describe(kind, observed, threshold)
    release_id = None
    rollback = False
    latest = latest_deployment(session, tenant_id, workload_id)
    if latest is not None:
        deployment, release = latest
        release_id = release.id
        elapsed = as_utc(at) - as_utc(deployment.created_at)
        if timedelta(0) <= elapsed <= RELEASE_SUSPECT_WINDOW:
            rollback = True
            minutes = int(elapsed.total_seconds() // 60)
            when = "less than a minute" if minutes < 1 else f"{minutes} min"
            summary += (
                f" It began {when} after release {release.artifact_digest[:19]} was "
                "deployed, so rolling that release back is recommended."
            )
    return MonitorAlert(
        tenant_id=tenant_id,
        workload_id=workload_id,
        kind=kind,
        severity="warning",
        state="open",
        summary=summary[:500],
        observed_value=observed,
        threshold=threshold,
        release_id=release_id,
        rollback_recommended=rollback,
        opened_at=at,
    )


def acknowledge_alert(session: Session, identity: RequestIdentity, alert_id: str) -> dict:
    bind_tenant(session, identity.tenant_id)
    alert = session.scalar(
        select(MonitorAlert).where(
            MonitorAlert.id == alert_id, MonitorAlert.tenant_id == identity.tenant_id
        )
    )
    if alert is None:
        raise service.not_found("Alert")
    workload = service.get_workload(session, identity, alert.workload_id)
    service.authorize_workload_change(session, identity, workload)
    if alert.state != "open":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"code": "alert_not_open", "message": f"This alert is already {alert.state}."},
        )
    alert.state = "acknowledged"
    alert.acknowledged_by = identity.actor_id
    alert.acknowledged_at = now()
    service.audit(session, identity, "monitoring.alert_acknowledged", alert, {"kind": alert.kind})
    session.commit()
    session.refresh(alert)
    return alert_read(alert, workload=workload)


def alert_read(alert: MonitorAlert, *, workload=None, team: tuple | None = None) -> dict:
    return {
        "id": alert.id,
        "workload_id": alert.workload_id,
        "kind": alert.kind,
        "severity": alert.severity,
        "state": alert.state,
        "summary": alert.summary,
        "observed_value": alert.observed_value,
        "threshold": alert.threshold,
        "release_id": alert.release_id,
        "rollback_recommended": alert.rollback_recommended,
        "opened_at": alert.opened_at,
        "acknowledged_by": alert.acknowledged_by,
        "acknowledged_at": alert.acknowledged_at,
        "resolved_at": alert.resolved_at,
        "workload_name": workload.name if workload is not None else None,
        "team_id": team[0] if team else None,
        "team_name": team[1] if team else None,
    }


# ---------- Reading ----------


def _workload_rows(session: Session, tenant_id: str, workload_ids: list[str] | None = None):
    query = (
        select(Workload, Project, Team)
        .join(Project, Project.id == Workload.project_id)
        .outerjoin(Team, Team.id == Project.team_id)
        .where(Workload.tenant_id == tenant_id)
    )
    if workload_ids is not None:
        query = query.where(Workload.id.in_(workload_ids))
    return {row[0].id: row for row in session.execute(query)}


def _workload_read(workload: Workload, project: Project, team: Team | None) -> dict:
    return {
        "id": workload.id,
        "name": workload.name,
        "workload_type": workload.workload_type,
        "project_id": project.id,
        "project_name": project.name,
        "team_id": team.id if team else None,
        "team_name": team.name if team else None,
    }


def _marker(deployment: Deployment, release: Release) -> dict:
    return {
        "deployment_id": deployment.id,
        "release_id": release.id,
        "artifact_digest": release.artifact_digest,
        "release_state": release.state,
        "strategy": deployment.strategy,
        "deployed_at": deployment.created_at,
    }


def _status(target: MonitorTarget | None, recent: Rollup, open_alerts: int, last_seen, at):
    if target is not None and target.last_status == "down" and target.last_checked_at:
        if at - as_utc(target.last_checked_at) <= NO_DATA_AFTER:
            return "down"
    if last_seen is None or at - as_utc(last_seen) > NO_DATA_AFTER:
        return "no_data"
    availability = recent.availability_percent
    if availability is not None and availability < 90:
        return "down"
    return "degraded" if open_alerts else "healthy"


def _health(
    target: MonitorTarget | None,
    row,
    points: list[MetricPoint],
    open_alerts: int,
    current: dict | None,
    at: datetime,
) -> dict:
    hour = Rollup()
    recent = Rollup()
    recent_since = minute_floor(at) - (ALERT_WINDOW_MINUTES - 1) * MINUTE
    by_minute: dict[datetime, MetricPoint] = {}
    for point in points:
        bucket = as_utc(point.bucket_start)
        hour.add(point)
        by_minute[bucket] = point
        if bucket >= recent_since:
            recent.add(point)
    start = minute_floor(at) - 59 * MINUTE
    sparkline: list[float | None] = []
    for index in range(60):
        point = by_minute.get(start + index * MINUTE)
        if point is None:
            sparkline.append(None)
            continue
        minute = Rollup()
        minute.add(point)
        sparkline.append(minute.p95_latency_ms or minute.probe_latency_ms)
    seen = [as_utc(point.updated_at) for point in points]
    if target is not None and target.last_checked_at is not None:
        seen.append(as_utc(target.last_checked_at))
    last_seen = max(seen) if seen else None
    return {
        "workload": _workload_read(*row),
        "status": _status(target, recent, open_alerts, last_seen, at),
        "summary": hour.summary(),
        "open_alerts": open_alerts,
        "current_release": current,
        "last_seen_at": last_seen,
        "target": target,
        "sparkline": sparkline,
    }


def _open_alert_counts(session: Session, tenant_id: str) -> dict[str, int]:
    return dict(
        session.execute(
            select(MonitorAlert.workload_id, func.count())
            .where(MonitorAlert.tenant_id == tenant_id, MonitorAlert.state.in_(OPEN_STATES))
            .group_by(MonitorAlert.workload_id)
        ).all()
    )


def list_service_health(session: Session, identity: RequestIdentity) -> list[dict]:
    """Every monitored workload with its status and last-hour summary."""
    service.assert_tenant(session, identity)
    at = now()
    targets = {
        target.workload_id: target
        for target in session.scalars(
            select(MonitorTarget).where(MonitorTarget.tenant_id == identity.tenant_id)
        )
    }
    if not targets:
        return []
    rows = _workload_rows(session, identity.tenant_id, list(targets))
    points: dict[str, list[MetricPoint]] = {}
    for point in _points(session, identity.tenant_id, minute_floor(at) - 59 * MINUTE):
        points.setdefault(point.workload_id, []).append(point)
    counts = _open_alert_counts(session, identity.tenant_id)
    current: dict[str, dict] = {}
    for deployment, release in session.execute(
        select(Deployment, Release)
        .join(Release, Release.id == Deployment.release_id)
        .where(Deployment.tenant_id == identity.tenant_id, Release.workload_id.in_(list(targets)))
        .order_by(Deployment.created_at.desc())
    ):
        current.setdefault(release.workload_id, _marker(deployment, release))
    results = [
        _health(
            targets[workload_id],
            rows[workload_id],
            points.get(workload_id, []),
            counts.get(workload_id, 0),
            current.get(workload_id),
            at,
        )
        for workload_id in targets
        if workload_id in rows
    ]
    order = {"down": 0, "degraded": 1, "no_data": 2, "healthy": 3}
    return sorted(results, key=lambda item: (order[item["status"]], item["workload"]["name"]))


def get_service_monitoring(
    session: Session, identity: RequestIdentity, workload_id: str, window: MonitoringWindow
) -> dict:
    workload = service.get_workload(session, identity, workload_id)
    at = now()
    span, step_seconds = WINDOWS[window]
    step = timedelta(seconds=step_seconds)
    target = get_target(session, identity.tenant_id, workload.id)
    rows = _workload_rows(session, identity.tenant_id, [workload.id])
    hour_points = _points(session, identity.tenant_id, minute_floor(at) - 59 * MINUTE, workload.id)
    latest = latest_deployment(session, identity.tenant_id, workload.id)
    counts = _open_alert_counts(session, identity.tenant_id)
    detail = _health(
        target,
        rows[workload.id],
        hour_points,
        counts.get(workload.id, 0),
        _marker(*latest) if latest else None,
        at,
    )

    # Steps align to the step size so the same data always lands in the same step.
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    end = minute_floor(at)
    start = end - span + MINUTE
    start = start - timedelta(seconds=(start - epoch).total_seconds() % step_seconds)
    steps = int((end - start) / step) + 1
    rollups = [Rollup() for _ in range(steps)]
    window_rollup = Rollup()
    for point in _points(session, identity.tenant_id, start, workload.id):
        index = int((as_utc(point.bucket_start) - start) / step)
        if 0 <= index < steps:
            rollups[index].add(point)
            window_rollup.add(point)
    series = [
        {
            "t": start + index * step,
            "requests": rollup.requests,
            "errors": rollup.errors,
            "error_rate_percent": rollup.error_rate_percent,
            "p95_latency_ms": rollup.p95_latency_ms,
            "availability_percent": rollup.availability_percent,
            "probe_latency_ms": rollup.probe_latency_ms,
            "cpu_percent": rollup.cpu_percent,
            "memory_mb": rollup.memory_mb,
        }
        for index, rollup in enumerate(rollups)
    ]
    releases = [
        _marker(deployment, release)
        for deployment, release in session.execute(
            select(Deployment, Release)
            .join(Release, Release.id == Deployment.release_id)
            .where(
                Deployment.tenant_id == identity.tenant_id,
                Release.workload_id == workload.id,
                Deployment.created_at >= start,
            )
            .order_by(Deployment.created_at)
        )
    ]
    workload_row = rows[workload.id]
    team = (workload_row[2].id, workload_row[2].name) if workload_row[2] else None
    alerts = [
        alert_read(alert, workload=workload, team=team)
        for alert in session.scalars(
            select(MonitorAlert)
            .where(
                MonitorAlert.tenant_id == identity.tenant_id,
                MonitorAlert.workload_id == workload.id,
            )
            .order_by(MonitorAlert.opened_at.desc())
            .limit(20)
        )
    ]
    slo_rollup = Rollup()
    for point in _points(
        session, identity.tenant_id, at - timedelta(days=SLO_WINDOW_DAYS), workload.id
    ):
        slo_rollup.add(point)
    goal = target.slo_availability_percent if target else 99.5
    sli = slo_rollup.availability_percent
    budget = None
    if sli is not None:
        # Share of the allowed unavailability that has not been used yet.
        budget = round(max(0.0, 100 * (1 - (100 - sli) / (100 - goal))), 1)
    detail.update(
        {
            "summary": window_rollup.summary(),
            "window": window,
            "step_seconds": step_seconds,
            "series": series,
            "releases": releases,
            "alerts": alerts,
            "slo": {
                "window_days": SLO_WINDOW_DAYS,
                "availability_percent": sli,
                "availability_target": goal,
                "error_budget_remaining_percent": budget,
            },
        }
    )
    return detail


def list_alerts(session: Session, identity: RequestIdentity, state: str | None) -> list[dict]:
    service.assert_tenant(session, identity)
    query = select(MonitorAlert).where(MonitorAlert.tenant_id == identity.tenant_id)
    if state == "active":
        query = query.where(MonitorAlert.state.in_(OPEN_STATES))
    elif state is not None:
        query = query.where(MonitorAlert.state == state)
    alerts = list(session.scalars(query.order_by(MonitorAlert.opened_at.desc()).limit(200)))
    rows = _workload_rows(session, identity.tenant_id, list({a.workload_id for a in alerts}))
    results = []
    for alert in alerts:
        workload, _, team = rows[alert.workload_id]
        results.append(
            alert_read(alert, workload=workload, team=(team.id, team.name) if team else None)
        )
    return results


def purge_old_points(session: Session, at: datetime) -> int:
    """Delete per-minute telemetry past the retention window. Alerts are kept as history."""
    cutoff = at - timedelta(days=get_settings().monitoring_retention_days)
    result = session.execute(delete(MetricPoint).where(MetricPoint.bucket_start < cutoff))
    return result.rowcount or 0


# ---------- Runtime lab ----------

RUNTIME_PROJECT_SLUG = "verideploy-runtime"
_READ_TOOLS = [
    {
        "name": "assess_release_readiness",
        "purpose": "Explain whether a release is ready from its retained facts",
        "access": "read",
        "scopes": ["releases:read"],
    },
    {
        "name": "explain_workload_controls",
        "purpose": "List the minimum release controls for a workload type",
        "access": "read",
        "scopes": ["controls:read"],
    },
]
RUNTIME_SERVICES = (
    ("VeriDeploy API", "application", "runtime_api_url", {"environment": "local"}),
    (
        "Release Advisor Agent",
        "ai_agent",
        "runtime_agent_url",
        {
            "model_provider": "Local deterministic composer",
            "model_id": "verideploy-release-advisor",
            "capabilities": ["release-readiness-advice"],
            "tools": _READ_TOOLS,
            "data_classification": "internal",
            "memory": "none",
            "telemetry_enabled": True,
        },
    ),
    (
        "Release Safety MCP Server",
        "mcp_server",
        "runtime_mcp_url",
        {
            "transport": "streamable_http",
            # The declared production endpoint; the collector uses the local URL below.
            "endpoint": "https://mcp.verideploy.test/mcp",
            "tools": _READ_TOOLS,
            "resource_scopes": ["releases:read", "controls:read"],
            "auth_method": "oauth2",
            "audience_validation": True,
            "issuer_validation": True,
            "token_passthrough": False,
            "user_consent_required": True,
            "task_context_binding": True,
        },
    ),
)


def register_runtime_lab(session: Session, identity: RequestIdentity) -> list[dict]:
    """Register the local API, agent and MCP processes as monitored services, idempotently."""
    from verideploy.schemas import ProjectCreate, WorkloadCreate

    settings = get_settings()
    service.assert_tenant(session, identity)
    project = session.scalar(
        select(Project).where(
            Project.tenant_id == identity.tenant_id, Project.slug == RUNTIME_PROJECT_SLUG
        )
    )
    if project is None:
        project = service.create_project(
            session,
            identity,
            ProjectCreate(
                slug=RUNTIME_PROJECT_SLUG,
                name="VeriDeploy Runtime",
                repository_url="https://github.com/verideploy/verideploy",
            ),
        )
    for name, workload_type, url_setting, profile in RUNTIME_SERVICES:
        workload = session.scalar(
            select(Workload).where(
                Workload.tenant_id == identity.tenant_id,
                Workload.project_id == project.id,
                Workload.name == name,
            )
        )
        if workload is None:
            workload = service.create_workload(
                session,
                identity,
                WorkloadCreate(
                    project_id=project.id,
                    name=name,
                    workload_type=workload_type,
                    profile=profile,
                ),
            )
        base = getattr(settings, url_setting).rstrip("/")
        if get_target(session, identity.tenant_id, workload.id) is None:
            configure_target(
                session,
                identity,
                workload.id,
                MonitorTargetUpdate(
                    health_url=f"{base}/health/ready", metrics_url=f"{base}/metrics"
                ),
            )
    return list_service_health(session, identity)
