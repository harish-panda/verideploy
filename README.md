# VeriDeploy

<p align="center">
  <img src="assets/brand/verideploy-logo-v1.png" alt="VeriDeploy logo" width="360">
</p>

**VeriDeploy: Evidence-Driven DevSecOps Release Safety for Cloud-Native and Agentic Workloads**

VeriDeploy is a final-semester project focused on preventing unsafe releases of cloud-native applications, AI agents, and MCP servers. It will combine automated security evidence, explainable release decisions, GitOps deployment, Kubernetes policy enforcement, progressive delivery, observability, and recovery.

## Project outcome

- Build and verify immutable container artifacts.
- Detect secrets, vulnerabilities, and insecure configurations before release.
- Generate SBOM and provenance evidence tied to the artifact digest.
- Produce an explainable approved, warning, or blocked decision with rule-level evidence.
- Promote approved releases through GitOps to a local Kubernetes cluster.
- Enforce workload and release policies independently at admission time.
- Demonstrate blue-green deployment, failure prevention, and Git-based rollback.
- Extend the platform to small AI-agent and MCP-server workloads.

## Current status

Phase 0 through Phase 5 engineering are complete. The platform now applies typed application, AI-agent and MCP-server profiles, agentic policy gates, tenant quotas and PostgreSQL row-level security on top of the existing local Kubernetes delivery path. Harish's Phase 5 explanation review remains open before final report work.

## Start here

1. [`AGENTS.md`](AGENTS.md) — Codex and contributor working rules
2. [`docs/PROJECT.md`](docs/PROJECT.md) — purpose, abstract, objectives, scope, and demo
3. [`docs/STATUS.md`](docs/STATUS.md) — current state and immediate queue
4. [`docs/ROADMAP.md`](docs/ROADMAP.md) — delivery phases
5. [`docs/README.md`](docs/README.md) — complete documentation map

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
