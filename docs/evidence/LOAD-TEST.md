# Load and Recovery Evidence (ADR 0029)

**Date:** 2026-09-30
**Tool:** `deploy/scripts/load_test.py`
**Environment:** one laptop (Apple M3 Pro, 11 cores, 18 GB). The load generator, both API
replicas, the worker and PostgreSQL 17 (Docker) all share it, so these numbers show relative
behaviour, not production capacity.

## Setup

- **API:** two replicas (`uvicorn`, one process each) with `VERIDEPLOY_JOB_DISPATCH=worker`
  and `VERIDEPLOY_BACKGROUND_ENABLED=false`.
- **Worker:** `python -m verideploy.worker`, polling every 2 s, with a full maintenance cycle
  every 5 s.
- **Database:** PostgreSQL on an empty schema. All three processes started at the same
  moment, so they raced to migrate. The advisory lock serialized them: the logs show no
  errors, and the database ended at `0013_worker_and_heartbeats`.
- **Load:**
  - 20 virtual users spread across both replicas.
  - About 90 percent reads: release list and stats, audit page, inbox, monitoring, catalog.
  - About 10 percent full release flows: create a release, upload five scans, queue an
    evaluation job.
  - Spread across 5 services.

## Results

| Run | Workers | Duration | Requests | Throughput | p50 | p95 | Errors | Jobs | Queue drained after load |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1: steady load | 1 | 40 s | 20,383 | 508 req/s | 37 ms | 64 ms | 0 % | 1,304 of 1,304 succeeded | 110 s (before fix) |
| 2: worker killed at 6 s, restarted at 26 s | 1 | 20 s | 8,844 | 439 req/s | 42 ms | 79 ms | 0 % | 821 of 821 succeeded | 95 s (before fix) |
| 3: after fix | 1 | 30 s | 10,842 | 360 req/s | 45 ms | 114 ms | 0 % | 663 of 663 succeeded | 2.9 s |
| 4: after fix | 2 | 30 s | 10,081 | 335 req/s | 48 ms | 124 ms | 0 % | 649 of 649 succeeded | 3.0 s |

Runs 3 and 4 had lower throughput because the database already held about 2,100 earlier
releases and their audit history.

## Findings

- **No job ran twice.** Across all 4,927 jobs, including two concurrent workers, none had
  more than one attempt. Claims stay exclusive under real contention on PostgreSQL.
- **A killed worker loses nothing.** Jobs queued while the worker was down waited, then all
  succeeded after it restarted. The dead worker's heartbeat went stale, and the System view
  showed it as gone.
- **Graceful stop.** SIGTERM logged "Received signal 15; finishing the current step", then
  "Worker stopped".
- **The audit chain held under load.** It verified at 19,143 sealed events after the runs,
  with no sealing lag at the end.
- **Measuring found a defect, now fixed.** The worker slept for its poll interval after every
  batch of 20 jobs, even when more were waiting. That capped it at about 10 jobs per second,
  so the queue took 59–110 s to drain. Now it sleeps only when the queue is empty, and the
  queue drains about 3 s after the load stops.
- **Stuck-job recovery isn't shown by these runs.** The worker was killed between jobs, so no
  job was left running. Recovery (requeue, then `timed_out`) is proven by
  `test_worker.py::test_stuck_jobs_are_retried_then_failed`.

## Reproduce

```bash
docker compose --profile integration up -d postgres-test
# Start two API replicas and a worker against it with the settings above, create an
# organization, then:
.venv/bin/python deploy/scripts/load_test.py --base-url http://127.0.0.1:8061 \
  --base-url http://127.0.0.1:8062 --org <org> --email <admin email> --password <password> \
  --users 20 --duration 30 --write-share 0.1 --report load.json
```
