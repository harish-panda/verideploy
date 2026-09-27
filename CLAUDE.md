# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

VeriDeploy is a final-semester project: an evidence-driven DevSecOps release-safety control
plane for cloud-native applications, AI agents, and MCP servers. It ingests supply-chain
evidence (SBOM, vulnerabilities, secrets, signatures, provenance), runs deterministic policy
rules to produce an explainable approved/warning/blocked decision, and promotes approved
releases through GitOps to a local Kubernetes (kind) cluster with progressive delivery
(rolling/canary/blue-green).

**Read before non-trivial work:** `AGENTS.md` (working rules, mission, learner-led development
model), `docs/STATUS.md` (current phase and what's authorized), `docs/PROJECT.md`,
`docs/MODULES.md` (module boundaries), `docs/TECH-STACK.md` (verified vs. deferred stack).

## Current project state — read this first

**The project is in final feature freeze.** Per `AGENTS.md` and `docs/STATUS.md`, Phases 0–6
and the runnable agent/MCP extension are complete. Only defect fixes, claim corrections,
report-template fitting, proof retention, rehearsal, and student learning sign-offs are
authorized — do not add new product features or services without the user explicitly
overriding this scope. Do not add a service unless its purpose, resource cost, and phase are
documented.

Other durable rules from `AGENTS.md` worth internalizing:
- Keep the core workload-neutral: applications, AI agents, and MCP servers share the same
  release-evidence model with workload-specific policy rules layered on top.
- Never collapse rule-level results into a single opaque score; always retain rule-level
  explanations and remediation.
- Use logical multi-tenancy (shared DB/cluster with tenant scoping) — not one DB/cluster per
  tenant.
- Update documentation in the same change as behavior; stale docs are a failed quality gate.
- Add an ADR under `docs/decisions/` for changes affecting boundaries, security, data,
  deployment, or major tooling.

## Commands

### API (Python 3.12 / FastAPI)

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/uvicorn verideploy.main:app --app-dir apps/api/src --reload
```

Interactive API contract: `http://localhost:8000/docs`. Release creation requires an
`Idempotency-Key` header.

Auth (ADR 0022, 0024): per-organization users with scrypt-hashed passwords in the RLS-covered
`users` table. There is no public sign-up. A seeded super admin (`platform_admin`, org
`verideploy`, `admin@verideploy.local` / `VeriDeploy@Admin2026` in development only) creates
organizations and their first admin via `/api/v1/organizations`; `POST /api/v1/tenants` also
requires `platform_admin`. `POST /api/v1/auth/login` takes org short name (`tenant_slug`) + email +
password; `POST /api/v1/auth/password` changes a password; `GET`/`POST /api/v1/users` is admin
member management. Login failures all return the same `401 invalid_credentials`. Outside
`development` the API refuses the default HS256 secret and never seeds the default admin
password. In `development`, protected routes still accept `X-Tenant-ID`/`X-Actor-ID`/`X-Role`
dev headers (tests use `PLATFORM_HEADERS` from `conftest.py` to create tenants). The UI calls
tenants "organizations" (see the Product Language table in `docs/ux/DESIGN-SYSTEM.md`); API
field names are unchanged.

Validation:

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest --cov=verideploy --cov-report=term-missing
```

Run a single test:

```bash
.venv/bin/pytest apps/api/tests/test_release_flow.py::test_name -q
```

`postgres`-marked tests require the disposable PostgreSQL integration DB (via
`docker compose up --build`); they're skipped otherwise.

Migrations (Alembic; local API startup auto-upgrades to head — do not use `alembic stamp` on
an unfamiliar database):

```bash
.venv/bin/alembic current
.venv/bin/alembic upgrade head
.venv/bin/alembic history
```

Local DB is persistent SQLite at `.local/data/verideploy.db`. Backup/inspect:

```bash
.venv/bin/python -m verideploy.db_admin info
.venv/bin/python -m verideploy.db_admin backup --output .local/backups/pre-presentation.db
```

See `docs/operations/LOCAL-DATA-AND-BACKUP.md` before restoring or preparing a demo.

### Portal (React 19 / TypeScript / Vite)

```bash
cd apps/portal
npm install
npm run dev       # http://localhost:5173 (Vite binds ::1, so 127.0.0.1 fails), proxies API at 127.0.0.1:8000
npm run lint
npm run test
npm run build
npm run test:e2e  # Playwright
```

To point the dev portal at the API running in kind:
`VERIDEPLOY_API_TARGET=http://127.0.0.1:30080 npm run dev`

### Full stack / Kubernetes

```bash
docker compose up --build              # Postgres + API + built portal at http://127.0.0.1:3000
./deploy/scripts/final-proof.sh         # fail-closed 7-gate proof (kind context kind-verideploy)
./deploy/scripts/demo-three-workloads.sh  # app + agent + MCP live demo
```

Proof results are retained in `docs/evidence/FINAL-VERIFICATION.md` — do not hand-edit that
file outside of a proof run; regenerate it instead.

## Architecture

**Modular monolith, not microservices** (see `docs/MODULES.md` for the full module list).
One FastAPI app + one SQLAlchemy schema + one portal, with logical module boundaries inside.
As of the post-freeze agent/MCP extension, three separate local *processes* run against the
same evidence/policy model: the FastAPI control plane, a bounded release-advisor agent, and an
MCP server (official MCP SDK, Streamable HTTP transport) — see
`apps/api/src/verideploy/demo_workloads/`.

### API source layout (`apps/api/src/verideploy/`)

- `domain/` — the core: `models.py` (SQLAlchemy models), `enums.py`, `lifecycle.py` (release
  state machine — see `ALLOWED_TRANSITIONS`), `policy.py` (deterministic, versioned rule
  packs producing approved/warning/blocked with named remediation), `service.py` (the large
  orchestration layer — release creation, evidence ingestion, evaluation, deployment,
  progressive rollout logic), `workload_profiles.py` (application/agent/MCP profile
  validation).
- `api/routes.py` + `api/dependencies.py` — HTTP layer; `dependencies.py` resolves
  tenant/actor identity and RBAC from request headers/bearer claims.
- `supply_chain/normalizers.py` — converts producer-specific evidence formats (CycloneDX,
  Trivy, Gitleaks, Cosign, SLSA) into canonical, hashed, artifact-bound evidence records
  without discarding the raw report.
- `security/tokens.py` — signed local bearer claim handling (OIDC-compatible shape, not a
  real IdP).
- `schemas.py` — Pydantic request/response contracts.
- `jobs.py` + `migrations.py` — DB-backed async job dispatcher and Alembic upgrade-on-startup.
- `demo_workloads/` — the standalone `agent.py` (deterministic release-advisor, optional
  Ollama explanation adapter) and `mcp_server.py` (read-only structured tool calls); these are
  intentionally bounded and cannot mutate releases or run arbitrary tools.

### Release lifecycle

Releases move through a strict state machine (`domain/lifecycle.py`):
`EVIDENCE_PENDING → EVALUATING → {APPROVED | WARNING | BLOCKED}`, and any terminal state can
only re-enter via `EVIDENCE_PENDING` (new evidence revision invalidates the prior decision).
Evaluation reuses a cached decision when evidence is unchanged. Only a *current* `APPROVED`
decision is eligible for deployment; deployment manifests are digest-pinned, never tag-pinned.

### Policy engine

Versioned rule packs (`phase2-v1`, `phase5-workload-v1`, etc.) run in stable order and are
fail-closed on missing required evidence. Rules are plain Python today; OPA/Rego and Kyverno
are documented future extensions, not implemented. Workload-specific rules apply on top of the
shared evidence model for AI-agent and MCP-server workloads (capabilities, scopes, memory
bounds, human-approval-for-high-impact-actions, MCP OAuth/consent/task-binding checks).

### Deployment / GitOps / progressive delivery

`deploy/` holds Kustomize base + local overlay (`deploy/kustomize/`), Argo CD Application
manifest (`deploy/argocd/`), Argo Rollouts examples for rolling/canary/blue-green
(`deploy/rollouts/`), and orchestration scripts (`deploy/scripts/`, notably `final-proof.sh`,
`demo-three-workloads.sh`, `kind-up.sh`, `verify-*.sh`, `rollback-local.sh`). The API only
converts a current approved decision into a digest-pinned desired-state manifest; Argo CD
performs the actual sync/reconciliation, and Argo Rollouts drives progressive traffic shifts
with fail-closed SLO analysis (error rate, p95 latency, availability, min sample count) that
auto-promotes, auto-aborts, or requires an explicit rollback.

### Multi-tenancy

Tenant scoping is logical (shared SQLite/PostgreSQL schema with tenant-owned rows), enforced
at the application layer via `X-Tenant-ID`/actor identity plus PostgreSQL row-level-security
policies proved under the `postgres`-marked integration tests. Every tenant-owned table needs
RLS coverage and a non-owner isolation test when touched.

### Portal (`apps/portal/src/`)

React 19 + TypeScript + Vite, semantic CSS design tokens (no CSS framework), Lucide icons.
Routed SaaS layout (ADR 0023, `docs/ux/DESIGN-SYSTEM.md`): `router.ts` is a dependency-free
hash router (`#/`, `#/releases`, `#/releases/:id`, `#/audit`, `#/services`, `#/members`,
`#/organizations`, `#/settings`);
`App.tsx` owns session, theme and shared data and renders the shell (sidebar, top bar,
`components/Shell.tsx` scenario/account menus and toasts) around `pages/*`. `api.ts` is the
single API client boundary and sends `Authorization: Bearer` from the stored `TenantContext`.
Shared primitives live in `components/ui.tsx`; formatting in `format.ts` — use
`parseApiDate`/`formatDateTime` for API timestamps, which are UTC without an offset.

Playwright specs write into `docs/evidence/screenshots/`; restore those files with
`git checkout` after ad-hoc runs unless you are doing a proof run.

Vitest `globals` is NOT enabled, so Testing Library auto-cleanup does not register — a test
file with more than one `render` must call `cleanup()` in its own `afterEach`. Before
calling portal UI work done, check `docs/ux/FRONTEND-QUALITY-STANDARD.md` — async views need
loading/empty/partial/stale/error/success states, and destructive/approval/promotion/rollback
actions need consequence-aware confirmation.

## Documentation map

`docs/README.md` is the full documentation index. Notable entries: `docs/decisions/` (ADRs —
ADR 0019 freezes features, ADR 0020 documents the agent/MCP extension boundary),
`docs/evidence/EVIDENCE-INDEX.md` (proof retention), `docs/operations/` (demo runbooks, backup
procedures), `docs/security/` (threat model), `docs/learning/LEARNING-LOG.md` (student
sign-off tracking — not something to edit on Claude's own initiative; it records Harish's own
understanding).
