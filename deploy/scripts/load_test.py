"""A small, dependency-free load test for the VeriDeploy API (ADR 0029).

It signs in, then runs concurrent virtual users for a fixed time against one or more API
replicas. Most operations are reads the portal makes; a share are full release flows: create
a release, upload five scans and queue an evaluation job. Afterwards it waits for the queued
jobs to finish, so a slow or missing worker shows up as drain time. The run fails when the
error rate is above the threshold.

    .venv/bin/python deploy/scripts/load_test.py --base-url http://127.0.0.1:8000 \\
        --org acme-corp --email admin@acme.test --password '...' --users 20 --duration 60

Use --base-url several times to spread users across replicas. --report writes JSON results.
"""

import argparse
import asyncio
import itertools
import json
import random
import statistics
import sys
import time
import uuid
from collections import defaultdict

import httpx

READS = [
    ("list releases", 30, "GET", "/api/v1/releases?limit=25"),
    ("release stats", 15, "GET", "/api/v1/releases/stats"),
    ("audit page", 15, "GET", "/api/v1/audit-events?limit=25"),
    ("inbox", 10, "GET", "/api/v1/inbox"),
    ("monitoring", 10, "GET", "/api/v1/monitoring/services"),
    ("service catalog", 10, "GET", "/api/v1/projects"),
]

EVIDENCE = {
    "sbom": {"components": 42},
    "vulnerability_scan": {"critical": 0, "high": 0},
    "secret_scan": {"findings": 0},
    "signature": {"verified": True},
    "provenance": {"verified": True, "builder_id": "https://github.com/actions/runner"},
}


def percentile(values: list[float], share: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(share * (len(ordered) - 1))))
    return ordered[index]


class Recorder:
    def __init__(self):
        self.latencies: dict[str, list[float]] = defaultdict(list)
        self.errors: dict[str, int] = defaultdict(int)
        self.error_samples: list[str] = []

    async def call(self, client: httpx.AsyncClient, name: str, method: str, url: str, **kwargs):
        started = time.perf_counter()
        try:
            response = await client.request(method, url, **kwargs)
            failed = response.status_code >= 400
        except httpx.HTTPError as error:
            response, failed = None, True
            detail = type(error).__name__
        else:
            detail = f"HTTP {response.status_code}"
        self.latencies[name].append((time.perf_counter() - started) * 1000)
        if failed:
            self.errors[name] += 1
            if len(self.error_samples) < 10:
                self.error_samples.append(f"{name}: {detail}")
        return response

    def summary(self, seconds: float) -> dict:
        rows = {}
        for name, values in sorted(self.latencies.items()):
            rows[name] = {
                "requests": len(values),
                "errors": self.errors[name],
                "p50_ms": round(statistics.median(values), 1),
                "p95_ms": round(percentile(values, 0.95), 1),
                "p99_ms": round(percentile(values, 0.99), 1),
                "max_ms": round(max(values), 1),
            }
        total = sum(row["requests"] for row in rows.values())
        errors = sum(row["errors"] for row in rows.values())
        every = [value for values in self.latencies.values() for value in values]
        return {
            "requests": total,
            "errors": errors,
            "error_rate_percent": round(100 * errors / total, 3) if total else 0.0,
            "throughput_rps": round(total / seconds, 1) if seconds else 0.0,
            "p50_ms": round(statistics.median(every), 1) if every else 0.0,
            "p95_ms": round(percentile(every, 0.95), 1),
            "operations": rows,
            "error_samples": self.error_samples,
        }


async def sign_in(base: str, org: str, email: str, password: str) -> str:
    async with httpx.AsyncClient(base_url=base, timeout=15) as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"tenant_slug": org, "email": email, "password": password},
        )
        response.raise_for_status()
        return response.json()["access_token"]


async def prepare(client: httpx.AsyncClient, services: int) -> list[str]:
    """Create a project with a few services for the write path.

    Releases are spread across the services, and an admin run raises the per-service release
    quota, so the test measures the API rather than the organization's own limits.
    """
    await client.patch("/api/v1/tenant-controls", json={"max_releases_per_workload": 10_000})
    suffix = uuid.uuid4().hex[:8]
    project = await client.post(
        "/api/v1/projects",
        json={
            "slug": f"load-{suffix}",
            "name": f"Load test {suffix}",
            "repository_url": "https://example.com/load",
        },
    )
    project.raise_for_status()
    workload_ids = []
    for index in range(services):
        workload = await client.post(
            "/api/v1/workloads",
            json={
                "project_id": project.json()["id"],
                "name": f"Load test service {index + 1}",
                "workload_type": "application",
            },
        )
        workload.raise_for_status()
        workload_ids.append(workload.json()["id"])
    return workload_ids


async def release_flow(client, recorder: Recorder, workload_id: str, jobs: list[str]):
    seed = uuid.uuid4().hex
    created = await recorder.call(
        client,
        "create release",
        "POST",
        "/api/v1/releases",
        json={
            "workload_id": workload_id,
            "commit_sha": seed[:40],
            "artifact_digest": f"sha256:{(seed * 2)[:64]}",
        },
        headers={"Idempotency-Key": f"load-{seed}"},
    )
    if created is None or created.status_code >= 400:
        return
    release_id = created.json()["id"]
    for kind, payload in EVIDENCE.items():
        await recorder.call(
            client,
            "upload scan",
            "POST",
            f"/api/v1/releases/{release_id}/evidence",
            json={
                "kind": kind,
                "status": "pass",
                "source": "load-test",
                "content_hash": uuid.uuid4().hex * 2,
                "payload": payload,
            },
        )
    queued = await recorder.call(
        client, "queue evaluation", "POST", f"/api/v1/releases/{release_id}/evaluation-jobs"
    )
    if queued is not None and queued.status_code == 202:
        jobs.append(queued.json()["id"])


async def virtual_user(client, recorder, workload_ids, write_share, stop_at, jobs):
    weights = [weight for _, weight, _, _ in READS]
    while time.monotonic() < stop_at:
        if random.random() < write_share:
            await release_flow(client, recorder, random.choice(workload_ids), jobs)
        else:
            name, _, method, url = random.choices(READS, weights=weights)[0]
            await recorder.call(client, name, method, url)


async def drain(client: httpx.AsyncClient, jobs: list[str], timeout: float) -> dict:
    """Wait for queued jobs to finish; report how long the queue took to empty."""
    started = time.monotonic()
    pending = set(jobs)
    statuses: dict[str, str] = {}
    while pending and time.monotonic() - started < timeout:
        for job_id in list(pending):
            response = await client.get(f"/api/v1/jobs/{job_id}")
            status = response.json().get("status") if response.status_code == 200 else "error"
            if status in ("succeeded", "failed", "error"):
                statuses[job_id] = status
                pending.discard(job_id)
        if pending:
            await asyncio.sleep(0.5)
    counts = defaultdict(int)
    for status in statuses.values():
        counts[status] += 1
    return {
        "jobs": len(jobs),
        "succeeded": counts["succeeded"],
        "failed": counts["failed"] + counts["error"],
        "unfinished": len(pending),
        "drain_seconds": round(time.monotonic() - started, 1),
    }


async def run(args) -> dict:
    token = await sign_in(args.base_url[0], args.org, args.email, args.password)
    headers = {"Authorization": f"Bearer {token}"}
    limits = httpx.Limits(max_connections=args.users * 2)
    clients = [
        httpx.AsyncClient(base_url=base, headers=headers, timeout=30, limits=limits)
        for base in args.base_url
    ]
    try:
        workload_ids = await prepare(clients[0], args.services)
        recorder = Recorder()
        jobs: list[str] = []
        started = time.monotonic()
        stop_at = started + args.duration
        rotation = itertools.cycle(clients)
        await asyncio.gather(
            *(
                virtual_user(
                    next(rotation), recorder, workload_ids, args.write_share, stop_at, jobs
                )
                for _ in range(args.users)
            )
        )
        elapsed = time.monotonic() - started
        result = recorder.summary(elapsed)
        result["queue"] = await drain(clients[0], jobs, args.drain_timeout)
        result["settings"] = {
            "users": args.users,
            "duration_seconds": args.duration,
            "write_share": args.write_share,
            "replicas": len(args.base_url),
        }
        return result
    finally:
        for client in clients:
            await client.aclose()


def print_report(result: dict) -> None:
    print(f"\n{'operation':<18}{'requests':>9}{'errors':>8}{'p50 ms':>9}{'p95 ms':>9}{'p99 ms':>9}")
    for name, row in result["operations"].items():
        print(
            f"{name:<18}{row['requests']:>9}{row['errors']:>8}"
            f"{row['p50_ms']:>9}{row['p95_ms']:>9}{row['p99_ms']:>9}"
        )
    print(
        f"\n{result['requests']} requests, {result['throughput_rps']} req/s, "
        f"p95 {result['p95_ms']} ms, errors {result['error_rate_percent']}%"
    )
    queue = result["queue"]
    print(
        f"Jobs: {queue['succeeded']}/{queue['jobs']} succeeded, {queue['failed']} failed, "
        f"{queue['unfinished']} unfinished; queue drained in {queue['drain_seconds']} s"
    )
    for sample in result["error_samples"]:
        print(f"  error: {sample}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--base-url", action="append", required=True)
    parser.add_argument("--org", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--users", type=int, default=10)
    parser.add_argument("--duration", type=float, default=30)
    parser.add_argument("--write-share", type=float, default=0.1)
    parser.add_argument("--services", type=int, default=5)
    parser.add_argument("--drain-timeout", type=float, default=120)
    parser.add_argument("--max-error-rate", type=float, default=1.0)
    parser.add_argument("--report")
    args = parser.parse_args()
    result = asyncio.run(run(args))
    print_report(result)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2)
    healthy = (
        result["error_rate_percent"] <= args.max_error_rate
        and result["queue"]["unfinished"] == 0
        and result["queue"]["failed"] == 0
    )
    return 0 if healthy else 1


if __name__ == "__main__":
    sys.exit(main())
