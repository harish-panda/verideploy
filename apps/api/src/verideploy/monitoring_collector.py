"""The built-in monitoring collector: probes health URLs and scrapes metrics (ADR 0026).

``collect_once`` runs one pass over every enabled target. The API runs it every
``VERIDEPLOY_MONITORING_INTERVAL_SECONDS`` in a background thread. Each target is claimed
with a short database lease first, so several API replicas never collect the same target
twice in one interval. Outbound requests go only to allowlisted hosts, never follow
redirects, time out quickly and read at most one megabyte. Only a status code or a short
error code is stored, never response content.
"""

import logging
import time
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import httpx
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from verideploy.config import get_settings
from verideploy.database import SessionLocal, bind_tenant
from verideploy.domain import monitoring
from verideploy.domain.enums import TenantStatus
from verideploy.domain.models import MonitorTarget, Tenant, now
from verideploy.observability.http_metrics import BUCKET_COUNT, parse_snapshot

logger = logging.getLogger("verideploy.monitoring")
MAX_METRICS_BYTES = 1_000_000
_last_purge: datetime | None = None


class CollectionError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _checked_get(client: httpx.Client, url: str) -> tuple[httpx.Response, bytes]:
    host = urlsplit(url).hostname or ""
    # Re-checked on every request: the allowlist may have narrowed since the URL was saved.
    if not get_settings().monitoring_host_allowed(host):
        raise CollectionError("host_not_allowed")
    try:
        with client.stream("GET", url, follow_redirects=False) as response:
            body = b""
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_METRICS_BYTES:
                    raise CollectionError("response_too_large")
            return response, body
    except httpx.TimeoutException as error:
        raise CollectionError("timeout") from error
    except httpx.HTTPError as error:
        raise CollectionError("connection_failed") from error


def _claim(session: Session, target_id: str, at: datetime, interval: int) -> bool:
    # Slightly shorter than the interval, so the same process can claim it next cycle.
    lease = at + timedelta(seconds=max(1, int(interval * 0.8)))
    result = session.execute(
        update(MonitorTarget)
        .where(
            MonitorTarget.id == target_id,
            or_(MonitorTarget.lease_until.is_(None), MonitorTarget.lease_until < at),
        )
        .values(lease_until=lease)
    )
    session.commit()
    return result.rowcount == 1


def _probe(client: httpx.Client, target: MonitorTarget) -> tuple[bool, float, str | None]:
    started = time.perf_counter()
    try:
        response, _ = _checked_get(client, target.health_url)
    except CollectionError as error:
        return False, (time.perf_counter() - started) * 1000, error.code
    latency = (time.perf_counter() - started) * 1000
    if 200 <= response.status_code < 300:
        return True, latency, None
    return False, latency, f"http_{response.status_code}"


def _scrape(client: httpx.Client, target: MonitorTarget, at: datetime) -> dict:
    response, body = _checked_get(client, target.metrics_url)
    if response.status_code != 200:
        raise CollectionError(f"metrics_http_{response.status_code}")
    snapshot = parse_snapshot(body.decode("utf-8", errors="replace"))
    previous = target.scrape_state or {}
    state = {
        "requests": snapshot.requests,
        "errors": snapshot.errors,
        "buckets": snapshot.buckets,
        "latency_sum_ms": snapshot.latency_sum_ms,
        "cpu_seconds": snapshot.cpu_seconds,
        "start_time": snapshot.start_time,
        "at": at.isoformat(),
    }
    delta = {"requests": 0, "errors": 0, "buckets": None, "latency_sum_ms": 0.0, "cpu": None}
    same_process = (
        previous
        and previous.get("start_time") == snapshot.start_time
        and snapshot.requests >= previous.get("requests", 0)
    )
    if same_process:
        delta["requests"] = snapshot.requests - previous["requests"]
        delta["errors"] = max(0, snapshot.errors - previous.get("errors", 0))
        old = previous.get("buckets") or [0] * BUCKET_COUNT
        delta["buckets"] = [max(0, a - b) for a, b in zip(snapshot.buckets, old, strict=True)]
        delta["latency_sum_ms"] = max(
            0.0, snapshot.latency_sum_ms - previous.get("latency_sum_ms", 0)
        )
        elapsed = (at - datetime.fromisoformat(previous["at"])).total_seconds()
        if (
            snapshot.cpu_seconds is not None
            and previous.get("cpu_seconds") is not None
            and elapsed > 0
        ):
            delta["cpu"] = round(
                max(0.0, snapshot.cpu_seconds - previous["cpu_seconds"]) / elapsed * 100, 2
            )
    elif previous:
        # The process restarted: everything it counted so far happened since the last scrape.
        delta.update(
            requests=snapshot.requests,
            errors=snapshot.errors,
            buckets=snapshot.buckets,
            latency_sum_ms=snapshot.latency_sum_ms,
        )
    # The first scrape only sets the baseline; its totals include traffic of unknown age.
    target.scrape_state = state
    memory_mb = None if snapshot.memory_bytes is None else round(snapshot.memory_bytes / 1048576, 1)
    return {**delta, "memory_mb": memory_mb}


def collect_target(
    session: Session, client: httpx.Client, target: MonitorTarget, at: datetime
) -> None:
    bind_tenant(session, target.tenant_id)
    probes = failures = 0
    probe_latency = 0.0
    error_code = None
    if target.health_url:
        healthy, probe_latency, error_code = _probe(client, target)
        probes, failures = 1, 0 if healthy else 1
    scraped = None
    if target.metrics_url:
        try:
            scraped = _scrape(client, target, at)
        except CollectionError as error:
            error_code = error_code or error.code
            if not target.health_url:
                # Without a health URL, a failed scrape is the availability signal.
                probes, failures = 1, 1
        else:
            if not target.health_url:
                probes = 1
    monitoring.record(
        session,
        target.tenant_id,
        target.workload_id,
        at,
        requests=scraped["requests"] if scraped else 0,
        errors=scraped["errors"] if scraped else 0,
        buckets=scraped["buckets"] if scraped else None,
        latency_sum_ms=scraped["latency_sum_ms"] if scraped else 0.0,
        probes=probes,
        probe_failures=failures,
        probe_latency_sum_ms=probe_latency if target.health_url else 0.0,
        cpu_percent=scraped["cpu"] if scraped else None,
        memory_mb=scraped["memory_mb"] if scraped else None,
    )
    target.last_checked_at = at
    target.last_status = "down" if failures else "up"
    target.last_error = error_code
    session.flush()
    monitoring.evaluate_workload(session, target.tenant_id, target.workload_id, at)


def collect_once(client: httpx.Client | None = None, at: datetime | None = None) -> int:
    """Collect every due target once; return how many were collected."""
    global _last_purge
    settings = get_settings()
    at = at or now()
    owns_client = client is None
    client = client or httpx.Client(timeout=settings.monitoring_timeout_seconds)
    collected = 0
    try:
        with SessionLocal() as session:
            # The collector serves every organization, like the evaluation job runner.
            targets = list(
                session.execute(
                    select(MonitorTarget.id, MonitorTarget.tenant_id)
                    .join(Tenant, Tenant.id == MonitorTarget.tenant_id)
                    .where(
                        MonitorTarget.enabled.is_(True),
                        or_(
                            MonitorTarget.health_url.is_not(None),
                            MonitorTarget.metrics_url.is_not(None),
                        ),
                        Tenant.status == TenantStatus.ACTIVE.value,
                    )
                )
            )
            for target_id, tenant_id in targets:
                if not _claim(session, target_id, at, settings.monitoring_interval_seconds):
                    continue
                try:
                    bind_tenant(session, tenant_id)
                    target = session.get(MonitorTarget, target_id)
                    collect_target(session, client, target, at)
                    session.commit()
                    collected += 1
                except Exception:
                    session.rollback()
                    logger.exception("Monitoring collection failed for target %s", target_id)
            if _last_purge is None or at - _last_purge >= timedelta(hours=1):
                monitoring.purge_old_points(session, at)
                session.commit()
                _last_purge = at
    finally:
        if owns_client:
            client.close()
    return collected
