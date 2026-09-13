# VeriDeploy

<p align="center">
  <img src="assets/brand/verideploy-logo-v1.png" alt="VeriDeploy logo" width="360">
</p>

**VeriDeploy: Evidence-Driven DevSecOps Release Safety for Cloud-Native and Agentic Workloads**

VeriDeploy is a final-semester project focused on preventing unsafe releases of cloud-native applications, AI agents, and MCP servers. It combines automated security evidence, explainable release decisions, GitOps deployment, progressive delivery, runtime verification and recovery in reproducible local profiles.

## Project outcome

- Build and verify immutable container artifacts.
- Detect secrets, vulnerabilities, and insecure configurations before release.
- Generate SBOM and provenance evidence tied to the artifact digest.
- Produce an explainable approved, warning, or blocked decision with rule-level evidence.
- Promote approved releases through GitOps to a local Kubernetes cluster.
- Evaluate workload and release policies before delivery and retain rule-level remediation.
- Demonstrate rolling, canary and blue-green delivery, failure prevention and rollback.
- Extend the platform to small AI-agent and MCP-server workloads.

## Current status

Phase 0 through Phase 6 engineering and report content are complete. A reviewer-requested post-freeze extension now runs the FastAPI control plane, a bounded release-advisor agent and a Streamable HTTP MCP server as separate local processes. The reproducible final gate covers API, portal, Kubernetes, GitOps, MCP integration and PostgreSQL RLS. Harish's narrated backup video, learning reviews and institution-specific report formatting remain student-owned finalization.

## Start here

1. [`AGENTS.md`](AGENTS.md) — Codex and contributor working rules
2. [`docs/PROJECT.md`](docs/PROJECT.md) — purpose, abstract, objectives, scope, and demo
3. [`docs/STATUS.md`](docs/STATUS.md) — current state and immediate queue
4. [`docs/ROADMAP.md`](docs/ROADMAP.md) — delivery phases
5. [`docs/README.md`](docs/README.md) — complete documentation map
6. [`docs/report/FINAL-REPORT-CONTENT.md`](docs/report/FINAL-REPORT-CONTENT.md) — final report source
7. [`docs/operations/FINAL-DEMO.md`](docs/operations/FINAL-DEMO.md) — presentation and recovery runbook
8. [`docs/operations/THREE-WORKLOAD-DEMO.md`](docs/operations/THREE-WORKLOAD-DEMO.md) — live API, agent and MCP proof

## Run the final proof

With Docker Desktop active and Kubernetes context `kind-verideploy` selected:

```bash
./deploy/scripts/final-proof.sh
```

The retained result is in
[`docs/evidence/FINAL-VERIFICATION.md`](docs/evidence/FINAL-VERIFICATION.md).

## Run all three workload types

```bash
./deploy/scripts/demo-three-workloads.sh
```

Open the portal at `http://127.0.0.1:3000`, select **Check services**, then select
**Run agent + MCP**. The default is a deterministic offline agent. Ollama is an optional
local explanation adapter, not a presentation dependency.

## Run the API

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/uvicorn verideploy.main:app --app-dir apps/api/src --reload
```

Open `http://localhost:8000/docs` for the interactive API contract. Protected Phase 1 routes currently require `X-Tenant-ID` and `X-Actor-ID` development headers; this is not the final authentication mechanism.

Release creation also requires an `Idempotency-Key` header. Reuse the same key only when retrying the identical request; generate a new key for a new intended release.

Database schemas are versioned with Alembic. Inspect or apply revisions with:

```bash
.venv/bin/alembic current
.venv/bin/alembic upgrade head
.venv/bin/alembic history
```

Local API startup also upgrades to the current revision. Do not use `alembic stamp` on an unknown database; stamping records a revision without executing its schema operations.

The default database is persistent local SQLite at `.local/data/verideploy.db`, outside Docker. Manage presentation backups with:

```bash
.venv/bin/python -m verideploy.db_admin info
.venv/bin/python -m verideploy.db_admin backup --output .local/backups/pre-presentation.db
```

See [`docs/operations/LOCAL-DATA-AND-BACKUP.md`](docs/operations/LOCAL-DATA-AND-BACKUP.md) before restoring or preparing the final demo.

To perform PostgreSQL compatibility and later row-level-security testing:

```bash
docker compose up --build
```

Run validation:

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest --cov=verideploy --cov-report=term-missing
```

## Run the portal

Keep the API running, then use a second terminal:

```bash
cd apps/portal
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The Vite development proxy connects to the API at `127.0.0.1:8000`. To run the containerized PostgreSQL, API and production-built portal together, use `docker compose up --build` and open `http://127.0.0.1:3000`.

To use the API running in kind instead, start the portal with:

```bash
VERIDEPLOY_API_TARGET=http://127.0.0.1:30080 npm run dev
```

Portal validation:

```bash
cd apps/portal
npm run lint
npm run test
npm run build
npm run test:e2e
```
