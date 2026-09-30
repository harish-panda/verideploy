"""Release-aware service monitoring (ADR 0026)."""

from datetime import timedelta

import httpx
import pytest
from conftest import PLATFORM_HEADERS
from test_deployments import approve_release, create_deployment
from test_teams import create_org, create_project, create_workload
from verideploy.config import get_settings
from verideploy.database import SessionLocal
from verideploy.domain import monitoring
from verideploy.domain.models import MetricPoint, MonitorTarget, now
from verideploy.monitoring_collector import collect_once
from verideploy.observability.http_metrics import (
    BUCKET_COUNT,
    HttpMetrics,
    parse_snapshot,
)


def healthy_point(at, requests=200):
    # 200 fast requests, no errors and a passing probe.
    return {
        "at": at.isoformat(),
        "request_count": requests,
        "error_count": 0,
        "latency_samples_ms": [40, 60, 80, 90, 120],
        "probe_count": 2,
        "probe_failures": 0,
        "probe_latency_ms": 12,
        "cpu_percent": 12.5,
        "memory_mb": 180,
    }


def degraded_point(at):
    return {
        "at": at.isoformat(),
        "request_count": 400,
        "error_count": 40,
        "latency_samples_ms": [900, 1200, 1500, 2000, 3000],
        "probe_count": 2,
        "probe_failures": 1,
        "probe_latency_ms": 800,
    }


def push(client, headers, workload_id, points, source="test-load"):
    return client.post(
        f"/api/v1/workloads/{workload_id}/metrics",
        headers=headers,
        json={"source": source, "points": points},
    )


@pytest.fixture
def workload(client, headers):
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"slug": "shop", "name": "Shop", "repository_url": "https://example.com/shop"},
    ).json()
    return client.post(
        "/api/v1/workloads",
        headers=headers,
        json={"project_id": project["id"], "name": "Shop API", "workload_type": "application"},
    ).json()


def test_metrics_text_round_trips_through_the_parser():
    metrics = HttpMetrics("demo")
    for status, seconds in [(200, 0.02), (200, 0.3), (503, 1.2), (201, 0.04)]:
        metrics.observe("GET", "/orders/{order_id}", status, seconds)
    text = metrics.render()
    assert 'route="/orders/{order_id}",status="503"} 1' in text
    snapshot = parse_snapshot(text)
    assert snapshot.requests == 4
    assert snapshot.errors == 1
    assert sum(snapshot.buckets) == 4
    assert snapshot.buckets[0] == 1 and snapshot.buckets[1] == 1
    assert round(snapshot.latency_sum_ms) == 1560
    assert snapshot.cpu_seconds is not None and snapshot.memory_bytes > 0


def test_percentiles_and_sample_scaling():
    buckets = [0] * BUCKET_COUNT
    buckets[2] = 90  # 50-100 ms
    buckets[5] = 10  # 500-1000 ms
    assert monitoring.latency_quantile(buckets, 0.5) == pytest.approx(77.8, abs=0.1)
    assert monitoring.latency_quantile(buckets, 0.95) == 750.0
    assert monitoring.latency_quantile([0] * BUCKET_COUNT, 0.95) is None
    scaled = monitoring.buckets_from_samples([10, 10, 700], request_count=301)
    assert sum(scaled) == 301
    assert scaled[0] > scaled[5] > 0


def test_pushed_metrics_appear_in_overview_and_detail(client, headers, workload):
    current = now()
    points = [healthy_point(current - timedelta(minutes=offset)) for offset in range(10)]
    accepted = push(client, headers, workload["id"], points)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json() == {"accepted": 10, "opened_alerts": []}

    overview = client.get("/api/v1/monitoring/services", headers=headers).json()
    assert len(overview) == 1
    service = overview[0]
    assert service["status"] == "healthy"
    assert service["workload"]["name"] == "Shop API"
    assert service["summary"]["availability_percent"] == 100.0
    assert service["summary"]["error_rate_percent"] == 0.0
    assert service["summary"]["p95_latency_ms"] <= 250
    assert service["summary"]["requests_per_minute"] == 200.0
    assert service["target"]["slo_availability_percent"] == 99.5
    assert len(service["sparkline"]) == 60
    assert service["sparkline"][-1] is not None and service["sparkline"][0] is None

    detail = client.get(
        f"/api/v1/workloads/{workload['id']}/monitoring?window=1h", headers=headers
    ).json()
    assert detail["step_seconds"] == 60
    assert len(detail["series"]) == 60
    filled = [point for point in detail["series"] if point["requests"]]
    assert len(filled) == 10
    assert filled[-1]["cpu_percent"] == 12.5 and filled[-1]["memory_mb"] == 180
    assert detail["slo"]["availability_percent"] == 100.0
    assert detail["slo"]["error_budget_remaining_percent"] == 100.0
    week = client.get(
        f"/api/v1/workloads/{workload['id']}/monitoring?window=7d", headers=headers
    ).json()
    assert week["step_seconds"] == 7200
    assert sum(point["requests"] for point in week["series"]) == 2000


def test_breach_after_a_deploy_opens_alerts_that_blame_the_release(client, headers, release):
    approve_release(client, headers, release)
    deployment = create_deployment(client, headers, release, strategy="canary").json()
    workload_id = release["workload_id"]
    current = now()
    push(client, headers, workload_id, [healthy_point(current - timedelta(minutes=3))])

    response = push(client, headers, workload_id, [degraded_point(current)])
    assert response.status_code == 200, response.text
    opened = {alert["kind"]: alert for alert in response.json()["opened_alerts"]}
    assert set(opened) == {"availability", "latency", "error_rate"}
    latency = opened["latency"]
    assert latency["release_id"] == release["id"]
    assert latency["rollback_recommended"] is True
    assert "rolling that release back is recommended" in latency["summary"]
    assert opened["availability"]["severity"] == "critical"

    overview = client.get("/api/v1/monitoring/services", headers=headers).json()[0]
    # One of four probes failed in five minutes: 75% availability counts as down.
    assert overview["status"] == "down"
    assert overview["open_alerts"] == 3
    assert overview["current_release"]["deployment_id"] == deployment["id"]
    detail = client.get(f"/api/v1/workloads/{workload_id}/monitoring", headers=headers).json()
    assert [marker["release_id"] for marker in detail["releases"]] == [release["id"]]
    audit = client.get("/api/v1/audit-events", headers=headers).json()
    opened_events = [event for event in audit if event["action"] == "monitoring.alert_opened"]
    assert len(opened_events) == 3
    assert opened_events[0]["actor_id"] == "system:monitor"

    # Pushing the same breach again updates the open alerts instead of duplicating them.
    again = push(client, headers, workload_id, [degraded_point(current)])
    assert again.json()["opened_alerts"] == []

    # Five healthy minutes later the objectives are met again and every alert resolves.
    later = current + timedelta(minutes=6)
    with SessionLocal() as session:
        for offset in range(5):
            monitoring.record(
                session,
                release["tenant_id"],
                workload_id,
                later - timedelta(minutes=offset),
                requests=100,
                buckets=[100] + [0] * (BUCKET_COUNT - 1),
                probes=2,
            )
        session.flush()
        assert monitoring.evaluate_workload(session, release["tenant_id"], workload_id, later) == []
        session.commit()
    resolved = client.get("/api/v1/monitoring/alerts?state=resolved", headers=headers).json()
    assert len(resolved) == 3
    assert client.get("/api/v1/monitoring/alerts?state=active", headers=headers).json() == []


def test_breach_without_a_recent_deploy_does_not_recommend_rollback(client, headers, workload):
    response = push(client, headers, workload["id"], [degraded_point(now())])
    alerts = response.json()["opened_alerts"]
    assert alerts and all(alert["rollback_recommended"] is False for alert in alerts)
    assert all(alert["release_id"] is None for alert in alerts)


def test_objectives_are_configurable_and_small_samples_are_not_judged(client, headers, workload):
    configured = client.put(
        f"/api/v1/workloads/{workload['id']}/monitor",
        headers=headers,
        json={"slo_availability_percent": 99.9, "slo_p95_latency_ms": 2500},
    )
    assert configured.status_code == 200, configured.text
    assert configured.json()["slo_p95_latency_ms"] == 2500
    # Ten slow requests and no probes are too few to judge.
    sample = {"at": now().isoformat(), "request_count": 10, "latency_samples_ms": [4000]}
    assert push(client, headers, workload["id"], [sample]).json()["opened_alerts"] == []
    # With a 2.5 s objective, a one-second p95 is fine, but the error rate is not.
    busy = {
        "at": now().isoformat(),
        "request_count": 300,
        "error_count": 5,
        "latency_samples_ms": [900],
    }
    kinds = {
        alert["kind"]
        for alert in push(client, headers, workload["id"], [busy]).json()["opened_alerts"]
    }
    assert kinds == {"error_rate", "availability"}


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/latest/meta-data",
        "http://internal.example.com/health",
        "ftp://127.0.0.1/health",
        "http://user:secret@127.0.0.1/health",
        "/health/ready",
    ],
)
def test_monitoring_urls_must_be_allowlisted(client, headers, workload, url):
    response = client.put(
        f"/api/v1/workloads/{workload['id']}/monitor", headers=headers, json={"health_url": url}
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "monitor_url_not_allowed"


def test_push_validation(client, headers, workload):
    current = now()
    cases = [
        {"at": current.isoformat(), "request_count": 1, "error_count": 2},
        {"at": current.isoformat(), "probe_count": 1, "probe_failures": 2},
        {"at": current.isoformat(), "request_count": 5, "latency_buckets": [1, 2]},
        {"at": current.isoformat(), "request_count": 1, "latency_buckets": [5] + [0] * 8},
    ]
    for case in cases:
        assert push(client, headers, workload["id"], [case]).status_code == 422
    stale = push(client, headers, workload["id"], [healthy_point(current - timedelta(days=2))])
    assert stale.status_code == 422
    assert stale.json()["detail"]["code"] == "metric_out_of_range"
    future = push(client, headers, workload["id"], [healthy_point(current + timedelta(hours=1))])
    assert future.status_code == 422


class FakeService:
    """Answers the collector's health and metrics requests like a real instrumented process."""

    def __init__(self):
        self.metrics = HttpMetrics("fake")
        self.health_status = 200
        self.start_time = 1000.0
        self.requests: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request.url.path)
        if request.url.path == "/health/ready":
            return httpx.Response(self.health_status, json={"status": "ready"})
        lines = [
            line
            for line in self.metrics.render().splitlines()
            if not line.startswith("process_start_time_seconds")
        ]
        lines.append(f"process_start_time_seconds {self.start_time}")
        return httpx.Response(200, text="\n".join(lines))


def configure_local(client, headers, workload_id):
    response = client.put(
        f"/api/v1/workloads/{workload_id}/monitor",
        headers=headers,
        json={
            "health_url": "http://127.0.0.1:9999/health/ready",
            "metrics_url": "http://127.0.0.1:9999/metrics",
        },
    )
    assert response.status_code == 200, response.text


def test_collector_probes_scrapes_and_turns_totals_into_deltas(client, headers, workload):
    configure_local(client, headers, workload["id"])
    fake = FakeService()
    http = httpx.Client(transport=httpx.MockTransport(fake.handler))
    for _ in range(50):
        fake.metrics.observe("GET", "/", 200, 0.05)
    start = now()

    assert collect_once(http, at=start) == 1
    # A second pass inside the lease collects nothing, so replicas never double-count.
    assert collect_once(http, at=start + timedelta(seconds=5)) == 0

    for _ in range(30):
        fake.metrics.observe("GET", "/", 200, 0.3)
    for _ in range(3):
        fake.metrics.observe("GET", "/", 500, 0.02)
    assert collect_once(http, at=start + timedelta(seconds=30)) == 1

    # The process restarts: its counters begin again from zero.
    fake.metrics = HttpMetrics("fake")
    fake.start_time = 2000.0
    for _ in range(7):
        fake.metrics.observe("GET", "/", 200, 0.01)
    assert collect_once(http, at=start + timedelta(minutes=1, seconds=5)) == 1

    with SessionLocal() as session:
        points = session.query(MetricPoint).filter_by(workload_id=workload["id"]).all()
        target = session.query(MonitorTarget).filter_by(workload_id=workload["id"]).one()
        assert target.last_status == "up" and target.last_error is None
    # The first scrape set the baseline, so only the 33 later requests and the 7 after the
    # restart were counted.
    assert sum(point.request_count for point in points) == 40
    assert sum(point.error_count for point in points) == 3
    assert sum(point.probe_count for point in points) == 3
    assert all(point.memory_mb for point in points)
    assert fake.requests.count("/health/ready") == 3


def test_collector_marks_failing_services_down(client, headers, workload, monkeypatch):
    configure_local(client, headers, workload["id"])
    fake = FakeService()
    fake.health_status = 503
    http = httpx.Client(transport=httpx.MockTransport(fake.handler))
    start = now()
    collect_once(http, at=start)
    collect_once(http, at=start + timedelta(seconds=30))

    overview = client.get("/api/v1/monitoring/services", headers=headers).json()[0]
    assert overview["status"] == "down"
    assert overview["target"]["last_error"] == "http_503"
    assert {
        alert["kind"] for alert in client.get("/api/v1/monitoring/alerts", headers=headers).json()
    } == {"availability"}

    # Narrowing the allowlist stops collection at once, even for URLs saved earlier.
    monkeypatch.setattr(get_settings(), "monitoring_allowed_hosts", "api")
    fake.health_status = 200
    before = len(fake.requests)
    collect_once(http, at=start + timedelta(minutes=2))
    assert len(fake.requests) == before
    with SessionLocal() as session:
        target = session.query(MonitorTarget).filter_by(workload_id=workload["id"]).one()
        assert target.last_error == "host_not_allowed"


def test_collector_skips_suspended_organizations(client, headers, tenant, workload):
    configure_local(client, headers, workload["id"])
    fake = FakeService()
    http = httpx.Client(transport=httpx.MockTransport(fake.handler))
    platform = {"X-Tenant-ID": "platform", "X-Actor-ID": "root", "X-Role": "platform_admin"}
    suspended = client.patch(
        f"/api/v1/organizations/{tenant['id']}", headers=platform, json={"status": "suspended"}
    )
    assert suspended.status_code == 200
    assert collect_once(http) == 0
    assert fake.requests == []


def test_retention_purges_old_points(client, headers, tenant, workload):
    current = now()
    with SessionLocal() as session:
        monitoring.record(
            session, tenant["id"], workload["id"], current - timedelta(days=8), requests=5
        )
        monitoring.record(session, tenant["id"], workload["id"], current, requests=5)
        session.commit()
        assert monitoring.purge_old_points(session, current) == 1
        session.commit()
        assert session.query(MetricPoint).filter_by(workload_id=workload["id"]).count() == 1


def test_monitoring_respects_tenants_and_team_ownership(client):
    acme = create_org(client, "acme")
    acme.add_team("payments", "Payments")
    acme.add_user("priya")
    acme.add_user("sam")
    acme.add_user("alex", role="approver")
    acme.add_member("payments", "priya")
    project = create_project(
        client, acme.headers["priya"], "checkout", acme.teams["payments"]["id"]
    ).json()
    workload = create_workload(client, acme.headers["priya"], project["id"]).json()
    alerts = push(client, acme.headers["priya"], workload["id"], [degraded_point(now())])
    alert_id = alerts.json()["opened_alerts"][0]["id"]

    # Another team's developer can read but cannot push, configure or acknowledge.
    sam = acme.headers["sam"]
    assert client.get(f"/api/v1/workloads/{workload['id']}/monitoring", headers=sam).is_success
    assert push(client, sam, workload["id"], [healthy_point(now())]).status_code == 403
    assert (
        client.put(f"/api/v1/workloads/{workload['id']}/monitor", headers=sam, json={}).status_code
        == 403
    )
    assert (
        client.post(f"/api/v1/monitoring/alerts/{alert_id}/acknowledge", headers=sam).status_code
        == 403
    )
    # Approvers govern every team.
    acked = client.post(
        f"/api/v1/monitoring/alerts/{alert_id}/acknowledge", headers=acme.headers["alex"]
    )
    assert acked.status_code == 200
    assert acked.json()["acknowledged_by"] == "alex@acme.test"
    assert acked.json()["workload_name"] == "Checkout API"
    again = client.post(
        f"/api/v1/monitoring/alerts/{alert_id}/acknowledge", headers=acme.headers["alex"]
    )
    assert again.status_code == 409
    listed = client.get("/api/v1/monitoring/alerts?state=active", headers=acme.admin).json()
    assert {alert["team_name"] for alert in listed} == {"Payments"}

    # A different organization sees nothing and can touch nothing.
    globex = create_org(client, "globex")
    assert client.get("/api/v1/monitoring/services", headers=globex.admin).json() == []
    assert client.get("/api/v1/monitoring/alerts", headers=globex.admin).json() == []
    assert (
        client.get(
            f"/api/v1/workloads/{workload['id']}/monitoring", headers=globex.admin
        ).status_code
        == 404
    )
    assert push(client, globex.admin, workload["id"], [healthy_point(now())]).status_code == 404
    assert (
        client.post(
            f"/api/v1/monitoring/alerts/{alert_id}/acknowledge", headers=globex.admin
        ).status_code
        == 404
    )


def test_runtime_lab_registration_is_idempotent_and_admin_only(client, tenant, headers):
    admin = {**headers, "X-Role": "tenant_admin"}
    first = client.post("/api/v1/monitoring/runtime-lab", headers=admin)
    assert first.status_code == 200, first.text
    names = {item["workload"]["name"] for item in first.json()}
    assert names == {"VeriDeploy API", "Release Advisor Agent", "Release Safety MCP Server"}
    agent = next(item for item in first.json() if item["workload"]["workload_type"] == "ai_agent")
    assert agent["target"]["health_url"] == "http://127.0.0.1:8001/health/ready"
    assert agent["target"]["metrics_url"] == "http://127.0.0.1:8001/metrics"
    assert agent["status"] == "no_data"
    second = client.post("/api/v1/monitoring/runtime-lab", headers=admin)
    assert len(second.json()) == 3
    assert client.post("/api/v1/monitoring/runtime-lab", headers=headers).status_code == 403


def test_api_metrics_include_request_telemetry(client):
    client.get("/health/ready")
    body = client.get("/metrics").text
    assert "verideploy_releases_total" in body
    assert (
        'verideploy_http_requests_total{service="verideploy-api",method="GET",route="/health/ready"'
        in body
    )
    assert "process_resident_memory_bytes" in body
    assert PLATFORM_HEADERS  # the shared fixtures stay importable


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (httpx.ConnectTimeout("slow"), "timeout"),
        (httpx.ConnectError("refused"), "connection_failed"),
        ("huge", "response_too_large"),
    ],
)
def test_metrics_only_targets_record_scrape_failures(client, headers, workload, failure, code):
    response = client.put(
        f"/api/v1/workloads/{workload['id']}/monitor",
        headers=headers,
        json={"metrics_url": "http://127.0.0.1:9999/metrics"},
    )
    assert response.status_code == 200

    def handler(request: httpx.Request) -> httpx.Response:
        if failure == "huge":
            return httpx.Response(200, content=b"x" * 1_100_000)
        raise failure

    http = httpx.Client(transport=httpx.MockTransport(handler))
    assert collect_once(http) == 1
    with SessionLocal() as session:
        target = session.query(MonitorTarget).filter_by(workload_id=workload["id"]).one()
        point = session.query(MetricPoint).filter_by(workload_id=workload["id"]).one()
    # Without a health URL, a failed scrape counts as a failed availability probe.
    assert (target.last_status, target.last_error) == ("down", code)
    assert (point.probe_count, point.probe_failures) == (1, 1)
