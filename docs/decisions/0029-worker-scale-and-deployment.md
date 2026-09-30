# ADR 0029: A Separate Worker, Safe Concurrency, HA Deployment and Load Evidence

- **Status:** Accepted
- **Date:** 2026-09-30
- **Owner:** Harish
- **Relates to:** ADR 0003 (background jobs), ADR 0009 (local Kubernetes), ADR 0026, ADR 0028,
  roadmap phase E

## Context

Before this change:
- Evaluation jobs ran in the API process through FastAPI background tasks.
- Background work (audit sealing, monitoring collection) also ran inside the API.
- A job's claim was not atomic. A job left running by a crash stayed running forever.
- Several processes migrating at startup could race on an empty PostgreSQL database.
- The only Kubernetes profile stored SQLite on one volume, which limits the API to one
  replica.
- Nothing measured how the platform behaves under load.

## Decision

- **Atomic claims and recovery** (`jobs.py`).
  - A job is claimed by one conditional `UPDATE … WHERE status = 'queued'`, so exactly one
    process runs it.
  - Jobs running longer than `VERIDEPLOY_JOB_TIMEOUT_SECONDS` (300) are requeued, and fail
    as `timed_out` after `VERIDEPLOY_JOB_MAX_ATTEMPTS` (3). Both outcomes are audited.
  - Retrying is safe because evaluation reuses the decision for an unchanged evidence
    revision.
- **One maintenance cycle** (`maintenance.py`). The cycle recovers stuck jobs, runs queued
  jobs, seals audit chains, collects monitoring data and writes a heartbeat. Each step
  fails on its own without stopping the others. The API's background loop and the worker
  share it.
- **A separate worker** (`python -m verideploy.worker`).
  - It keeps claiming jobs while any are queued, and waits `VERIDEPLOY_WORKER_POLL_SECONDS`
    only when the queue is empty.
  - It runs the full cycle every monitoring interval and finishes its current step on
    SIGTERM.
  - With `VERIDEPLOY_JOB_DISPATCH=worker` the API only records jobs.
    `VERIDEPLOY_BACKGROUND_ENABLED=false` turns the API's own loop off.
  - Any number of workers may run: job claims, sealing and monitoring leases each admit one
    process.
- **Serialized migrations.** On PostgreSQL, Alembic takes a session advisory lock, so
  replicas and workers starting together migrate one at a time.
- **Operations visibility.**
  - `GET /api/v1/system/status` (super admins) reports the migration revision against
    head, queue counts, the oldest queued job's age, sealing lag and live processes.
    `process_heartbeats` holds platform state only, no tenant data.
  - `/metrics` adds `verideploy_jobs{status}` and `verideploy_audit_unsealed_events`.
  - A portal System page shows all of this and warns when jobs wait for an absent worker.
- **Deployment profiles.**
  - `deploy/kustomize/overlays/ha` runs PostgreSQL in a StatefulSet, 2 API replicas in
    staging mode with secrets, a PodDisruptionBudget, topology spread, startup probes and a
    worker. It uses its own namespace and NodePorts 30090–30092, so it can coexist with the
    local proof overlay, which is unchanged.
  - `deploy/helm/verideploy` packages the API, worker, PodDisruptionBudget, an optional
    HPA and secrets for an external PostgreSQL. It refuses to render without a database URL
    and a signing secret.
- **Load testing.** `deploy/scripts/load_test.py` (httpx, already a dependency) runs
  concurrent users against one or more replicas:
  - Reads mix the portal's list, stats, inbox, monitoring and catalog calls.
  - Writes are full release flows: create a release, upload five scans, queue an evaluation.
  - It reports percentiles, errors and the job queue's drain time, and fails above an error
    threshold.

## Alternatives Considered

- **Redis or another broker.** It would add a service. The database queue with atomic
  claims meets the measured load, and a broker adapter stays possible behind `jobs.py`.
- **`SELECT … FOR UPDATE SKIP LOCKED`** batching. It needs PostgreSQL. The conditional
  update works on both databases, and measurements showed no contention problem.
- **Moving the local proof profile to PostgreSQL.** It would change the retained proof path
  (`final-proof.sh`), so the HA profile is a separate overlay instead.

## Consequences

### Positive

- The API can scale out on PostgreSQL. Crashes never lose jobs or run them twice, and the
  queue recovers on its own.
- Operators see queue depth, sealing lag and process liveness without reading tenant data.
- The measured load and recovery behaviour is on record in `docs/evidence/LOAD-TEST.md`.

### Negative or Risk

- PostgreSQL in the HA overlay is a single instance. Database failover needs a managed
  service or an operator.
- The HA overlay and Helm chart were rendered, linted and templated, but not applied to a
  running cluster in this phase. The HA behaviour was proven with real processes on
  PostgreSQL instead.
- Load results come from one laptop that runs the load generator, the replicas, the worker
  and the database together, so they show relative behaviour, not capacity.
- A worker can still run a job twice if it stalls past the timeout but then resumes. The
  timeout must exceed the longest evaluation.

## Validation

- `apps/api/tests/test_worker.py`:
  - worker-only dispatch
  - exclusive claims
  - stuck-job retry, then timed-out failure
  - recent running jobs left alone
  - a full cycle with its heartbeat
  - step isolation
  - super-admin-only system status
  - queue gauges
  - the worker process running a cycle and handling a stop signal
- `apps/api/tests/test_postgres_integration.py` proves exclusive claims on PostgreSQL.
- `helm lint`, `helm template` (with and without autoscaling, an existing secret, and a
  refusal without secrets) and `kubectl kustomize` for both overlays.
- Live runs with two API replicas and one or two workers on PostgreSQL 17:
  - concurrent startup migrated once
  - about 500 requests per second at 0 percent errors
  - a worker killed mid-load lost no jobs
  - a SIGTERM stopped cleanly
  - the audit chain verified afterwards
  - no job ever ran twice across 4,927 jobs
  - measuring revealed that the worker slept between batches; fixing that cut queue drain
    time from 59 seconds to 3
