# Reliability Runbook (ADR 0029)

## Profiles

| Profile | Database | API | Background work | Use |
| --- | --- | --- | --- | --- |
| Local (`uvicorn`, `deploy/kustomize/overlays/local`) | SQLite | 1 process | In the API's loop | Demonstrations and the retained proof |
| HA (`deploy/kustomize/overlays/ha`, `deploy/helm/verideploy`) | PostgreSQL | 2 or more replicas | 1 or more workers | Scale-out and failure testing |

SQLite allows one writer, so never run more than one API replica on it.

## Objectives for the local profiles

These are the targets this project designs for, not measured guarantees.

- **Recovery point objective (RPO):** the last backup. Run
  `python -m verideploy.db_admin backup` before demonstrations. For PostgreSQL, take
  `pg_dump` at the same points.
- **Recovery time objective (RTO):** under 5 minutes. Restoring a backup and restarting
  migrates automatically (see `LOCAL-DATA-AND-BACKUP.md`).
- **Job completion:** a queued job starts within a few seconds while a worker is alive. A job
  interrupted by a crash is retried after `VERIDEPLOY_JOB_TIMEOUT_SECONDS`.
- **Audit sealing lag:** under one background interval, 30 seconds by default.

## Watch

- **System page** (super admins) or `GET /api/v1/system/status`: migration state, queue,
  sealing lag and processes.
- **`/metrics`:**
  - `verideploy_jobs{status="queued"}` rising with no `running` means no worker.
  - `verideploy_audit_unsealed_events` growing means the background loop is stopped.
  - `verideploy_http_request_duration_seconds` for latency.

## Failures and responses

| Symptom | Likely cause | Response |
| --- | --- | --- |
| Jobs stay queued; System warns "no worker has reported in" | The worker is stopped, or dispatch is `worker` with no worker deployed | Start `python -m verideploy.worker`, or set `VERIDEPLOY_JOB_DISPATCH=inline`. Queued jobs run in order. |
| A job stays "running" | Its process died mid-job | Nothing to do: after the timeout it is requeued, and after the last attempt it fails as `timed_out`. Both are in the audit log. |
| Queue grows during load | Workers cannot keep up | Add worker replicas; they share work safely. Check the host's CPU first, since workers compete with the API for it. |
| Audit events stay unsealed | The background loop is off everywhere | Enable `VERIDEPLOY_BACKGROUND_ENABLED` on one process, or run a worker. Verifying or exporting also seals immediately. |
| Integrity check reports a problem | Audit rows were edited, deleted or reordered in the database | Treat it as a security incident: preserve the database, compare with the last export (`python -m verideploy.security.audit_chain verify`), and restore from backup if needed. |
| A replica is not ready at startup | It is waiting for another process's migration (advisory lock), or the database is down | Readiness recovers on its own once the migration finishes. If the database is down, restore it first. |
| Monitoring shows every service "no data" | The collector is off, or a host is not in the allowlist | Check `VERIDEPLOY_MONITORING_ENABLED` and `VERIDEPLOY_MONITORING_ALLOWED_HOSTS`, and the target's last error on its page. |

## Load and recovery tests

`deploy/scripts/load_test.py` drives reads and full release flows and reports percentiles,
errors and queue drain time. Results and the recovery experiment (a killed worker, graceful
stop, concurrent migration) are in `docs/evidence/LOAD-TEST.md`.
