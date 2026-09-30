"""HTTP request metrics in Prometheus text format, without a third-party client (ADR 0026).

Every VeriDeploy process (control plane, agent and MCP server) mounts ``MetricsMiddleware``
and serves ``render()`` at ``/metrics``. The metric names match the Argo Rollouts analysis
template in ``deploy/rollouts/analysis-template.yaml``, so Prometheus and the built-in
collector read the same numbers. ``parse_snapshot`` is the collector's side: it reads the
text format back into cumulative totals.
"""

import os
import resource
import sys
import threading
import time
from dataclasses import dataclass, field

# Upper bounds in milliseconds; the last bucket is +Inf. Stored rollups use the same bounds.
LATENCY_BOUNDS_MS = (25, 50, 100, 250, 500, 1000, 2500, 5000)
BUCKET_COUNT = len(LATENCY_BOUNDS_MS) + 1
PROCESS_START = time.time()


def bucket_index(latency_ms: float) -> int:
    for index, bound in enumerate(LATENCY_BOUNDS_MS):
        if latency_ms <= bound:
            return index
    return len(LATENCY_BOUNDS_MS)


def resident_memory_bytes() -> int:
    """Current resident memory on Linux; peak resident memory elsewhere."""
    try:
        with open("/proc/self/statm") as statm:
            return int(statm.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, IndexError):
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # macOS reports bytes, Linux reports kilobytes.
        return peak if sys.platform == "darwin" else peak * 1024


class HttpMetrics:
    def __init__(self, service: str):
        self.service = service
        self._lock = threading.Lock()
        self._requests: dict[tuple[str, str, str], int] = {}
        self._buckets = [0] * BUCKET_COUNT
        self._latency_sum_seconds = 0.0

    def observe(self, method: str, route: str, status: int, seconds: float) -> None:
        key = (method, route, str(status))
        with self._lock:
            self._requests[key] = self._requests.get(key, 0) + 1
            self._buckets[bucket_index(seconds * 1000)] += 1
            self._latency_sum_seconds += seconds

    def render(self) -> str:
        with self._lock:
            requests = dict(self._requests)
            buckets = list(self._buckets)
            latency_sum = self._latency_sum_seconds
        service = self.service
        lines = [
            "# HELP verideploy_http_requests_total HTTP requests served.",
            "# TYPE verideploy_http_requests_total counter",
        ]
        for (method, route, status), count in sorted(requests.items()):
            lines.append(
                f'verideploy_http_requests_total{{service="{service}",method="{method}",'
                f'route="{route}",status="{status}"}} {count}'
            )
        lines += [
            "# HELP verideploy_http_request_duration_seconds HTTP request latency.",
            "# TYPE verideploy_http_request_duration_seconds histogram",
        ]
        cumulative = 0
        for bound, count in zip((*LATENCY_BOUNDS_MS, None), buckets, strict=True):
            cumulative += count
            le = "+Inf" if bound is None else f"{bound / 1000:g}"
            lines.append(
                f'verideploy_http_request_duration_seconds_bucket{{service="{service}",'
                f'le="{le}"}} {cumulative}'
            )
        label = f'{{service="{service}"}}'
        lines += [
            f"verideploy_http_request_duration_seconds_sum{label} {latency_sum:.6f}",
            f"verideploy_http_request_duration_seconds_count{label} {cumulative}",
            "# HELP process_cpu_seconds_total Total user and system CPU time.",
            "# TYPE process_cpu_seconds_total counter",
            f"process_cpu_seconds_total {time.process_time():.6f}",
            "# HELP process_resident_memory_bytes Resident memory size.",
            "# TYPE process_resident_memory_bytes gauge",
            f"process_resident_memory_bytes {resident_memory_bytes()}",
            "# HELP process_start_time_seconds Process start time since the epoch.",
            "# TYPE process_start_time_seconds gauge",
            f"process_start_time_seconds {PROCESS_START:.3f}",
        ]
        return "\n".join(lines) + "\n"


class MetricsMiddleware:
    """Pure ASGI middleware that times every HTTP request.

    The route template (for example ``/api/v1/releases/{release_id}``) is used as the label
    rather than the raw path, so identifiers never create unbounded label values.
    """

    def __init__(self, app, metrics: HttpMetrics, skip_paths: tuple[str, ...] = ("/metrics",)):
        self.app = app
        self.metrics = metrics
        self.skip_paths = skip_paths

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") in self.skip_paths:
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        status_holder = {"status": 500}

        async def capture(message):
            if message["type"] == "http.response.start":
                status_holder["status"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture)
        finally:
            route = scope.get("route")
            template = getattr(route, "path", None)
            if template is None:
                # Plain Starlette apps record only the matched endpoint. Their routes here
                # have no path parameters, so the raw path is a bounded label.
                template = scope.get("path", "unmatched") if scope.get("endpoint") else "unmatched"
            self.metrics.observe(
                scope.get("method", "GET"),
                template,
                status_holder["status"],
                time.perf_counter() - started,
            )


@dataclass
class Snapshot:
    """Cumulative totals read from one scrape of a ``/metrics`` endpoint."""

    requests: int = 0
    errors: int = 0
    buckets: list[int] = field(default_factory=lambda: [0] * BUCKET_COUNT)
    latency_sum_ms: float = 0.0
    cpu_seconds: float | None = None
    memory_bytes: float | None = None
    start_time: float | None = None


def _parse_line(line: str) -> tuple[str, dict[str, str], float] | None:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    if "{" in line:
        name, _, rest = line.partition("{")
        label_text, _, value_text = rest.rpartition("}")
        labels = {}
        for part in label_text.split('",'):
            key, _, value = part.partition("=")
            if key:
                labels[key.strip()] = value.strip().strip('"')
    else:
        name, _, value_text = line.partition(" ")
        labels = {}
    try:
        value = float(value_text.split()[0])
    except (ValueError, IndexError):
        return None
    return name.strip(), labels, value


def parse_snapshot(text: str) -> Snapshot:
    """Read VeriDeploy request metrics and standard process metrics from Prometheus text."""
    snapshot = Snapshot()
    cumulative_by_le: dict[str, float] = {}
    bounds = [f"{bound / 1000:g}" for bound in LATENCY_BOUNDS_MS] + ["+Inf"]
    for line in text.splitlines():
        parsed = _parse_line(line)
        if parsed is None:
            continue
        name, labels, value = parsed
        if name == "verideploy_http_requests_total":
            snapshot.requests += int(value)
            if labels.get("status", "").startswith("5"):
                snapshot.errors += int(value)
        elif name == "verideploy_http_request_duration_seconds_bucket":
            le = labels.get("le", "")
            cumulative_by_le[le] = cumulative_by_le.get(le, 0) + value
        elif name == "verideploy_http_request_duration_seconds_sum":
            snapshot.latency_sum_ms += value * 1000
        elif name == "process_cpu_seconds_total":
            snapshot.cpu_seconds = value
        elif name == "process_resident_memory_bytes":
            snapshot.memory_bytes = value
        elif name == "process_start_time_seconds":
            snapshot.start_time = value
    previous = 0.0
    for index, le in enumerate(bounds):
        current = cumulative_by_le.get(le, previous)
        snapshot.buckets[index] = max(0, int(current - previous))
        previous = current
    return snapshot
