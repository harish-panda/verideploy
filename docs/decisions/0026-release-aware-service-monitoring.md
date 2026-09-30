# ADR 0026: Release-Aware Service Monitoring

- **Status:** Accepted
- **Date:** 2026-09-27
- **Owner:** Harish
- **Relates to:** ADR 0017 (progressive delivery), ADR 0025 (teams), the post-freeze roadmap

## Context

VeriDeploy decided whether a release was safe to ship but stopped watching once it shipped.
Runtime verification and canary analysis accepted measurements typed into the API. The Argo
Rollouts analysis template already queried `verideploy_http_requests_total` and a latency
histogram, but no VeriDeploy process emitted those metrics. Harish asked for services to be
monitored inside the app after release. He chose built-in collection first, with Prometheus
optional, and moved this work ahead of roadmap phase B.

## Decision

- **Every VeriDeploy process emits Prometheus-format metrics** from a standard-library ASGI
  middleware (`observability/http_metrics.py`):
  - request counts by method, route template and status
  - a latency histogram
  - `process_cpu_seconds_total`, `process_resident_memory_bytes` and
    `process_start_time_seconds`

  The control plane, agent and MCP server all serve it at `/metrics`, under the names the
  analysis template already expects. Route templates rather than raw paths keep label
  cardinality bounded.
- **A built-in collector** (`monitoring_collector.py`) runs in the API every
  `VERIDEPLOY_MONITORING_INTERVAL_SECONDS` (30 by default) in a worker thread:
  - It probes each target's health URL and scrapes its metrics URL.
  - It turns cumulative counters into per-interval deltas, and detects process restarts
    from the start time.
  - A conditional-update lease on each target means several API replicas never collect the
    same target twice.
  - It skips suspended organizations.
- **Push ingestion.** `POST /api/v1/workloads/{id}/metrics` accepts intervals of requests,
  errors, latency buckets or samples, probes, CPU and memory. It serves services that cannot
  be scraped, pipelines and the demo load generator. Writes follow the ADR 0025 team
  ownership rule.
- **Storage.** One `metric_points` row per workload per minute merges all three sources.
  Latency is stored as fixed histogram buckets, so windows merge exactly and percentiles are
  interpolated like `histogram_quantile`. Rows older than
  `VERIDEPLOY_MONITORING_RETENTION_DAYS` (7) are purged hourly. Alerts are kept.
- **Objectives and alerts.** Each workload has availability, p95 latency and error-rate
  objectives (defaults 99.5%, 500 ms and 1%). After every collection or push, the last five
  minutes are compared with them:
  - Latency and error rate are judged only on at least 20 requests.
  - A breach opens one alert per objective, updates it while it lasts, and resolves it once
    the objective is met again.
  - The overview reports a 7-day availability error budget.
- **Release attribution.** When an alert opens within 30 minutes of the workload's latest
  deployment, it records that release and recommends rolling it back. The portal shows a
  rollback banner that links to the release. Alert changes are audited as
  `system:monitor`.
- **Server-side request safety.** Monitoring URLs must be absolute http or https URLs
  without embedded credentials, on a host in `VERIDEPLOY_MONITORING_ALLOWED_HOSTS`. The host
  is checked again on every request. The collector never follows redirects, times out after
  three seconds, reads at most 1 MB and stores only status or error codes, never response
  bodies.
- **Portal:**
  - **Monitoring page:** health grid, KPI tiles, health and team filters, 30-second
    refresh, and an alerts view with acknowledgement.
  - **Service page:** objective tiles with the error budget, seven time-series charts with
    objective lines and deploy markers, a keyboard-readable crosshair, a data-table view,
    alerts, and monitoring settings.
  - **Charts** are dependency-free SVG. The series color is its own validated token, and
    status colors stay reserved for status badges.
  - **Runtime lab:** "Monitor the runtime lab" registers the real API, agent and MCP
    processes. Demo releases push labelled load-generator telemetry.
- **Optional add-on.** The `observability` compose profile adds Prometheus (v3.1.0) and
  Grafana (11.4.0), with a provisioned dashboard over the same endpoints, using about 350 MB
  of memory. It is off by default and never required.

## Alternatives Considered

- **Prometheus as the only source.** Closer to production, but it adds a required container,
  and the demo fails whenever Prometheus is down. It stays optional.
- **A time-series database.** Unnecessary at one-minute resolution with seven days kept.
  The existing database, with a composite index, is enough.
- **Storing percentiles instead of buckets.** Percentiles cannot be merged across minutes
  or windows. Buckets can.
- **An OpenTelemetry SDK.** It would be a new runtime dependency for data the middleware
  already produces. It remains a future export path.

## Consequences

### Positive

- Every released service is watched against explicit objectives. A regression right after a
  deploy names the release responsible and points to the rollback.
- The canary analysis template now has real metrics to query.
- Collection needs no new container, and the optional profile gives operators Grafana.

### Negative or Risk

- The collector runs inside the API process. A very large number of targets would compete
  with requests, so a separate worker is phase E work.
- Monitoring URLs are server-side requests. The allowlist is the control, and operators must
  keep it narrow.
- Deltas start at the second scrape. Traffic between the last scrape and a crash is lost.
- The analysis template's Prometheus address assumes a cluster Prometheus, which the local
  kind profile does not install.
- Demo telemetry comes from a load generator and is labelled as such. It is not a
  measurement of a real process.

## Validation

- `apps/api/tests/test_monitoring.py`:
  - metrics round-trip and percentile interpolation
  - pushed telemetry in the overview and detail
  - alerts attributed to a release after a deploy, updated and resolved
  - no rollback advice without a recent deploy
  - configurable objectives and minimum samples
  - URL allowlisting and push validation
  - collector deltas, restarts and leases, and the failure codes for timeout, connection,
    oversize response and a narrowed allowlist
  - suspended organizations skipped, retention purge
  - team and organization isolation, runtime-lab registration, and the API's `/metrics`
- `apps/api/tests/test_postgres_integration.py` asserts that every tenant-owned table,
  including the three new ones, has row-level security.
- `apps/portal/src/pages/Monitoring.test.tsx` covers:
  - the health grid and its filters
  - runtime-lab registration
  - alerts and acknowledgement
  - the service page: charts, keyboard readout, data table and settings save
  - viewer read-only mode
- A live browser run against a scratch API, with the real agent and MCP processes, confirmed:
  - real scraped data for all three processes
  - a healthy and a failing demo release
  - the rollback banner
  - desktop, mobile and dark layouts
