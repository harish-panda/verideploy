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

**Phases 0–6 and the runnable agent/MCP extension are complete, and the feature freeze was
lifted on 2026-09-27 for a six-phase enterprise roadmap** (A teams and service ownership, B
portal and UX, C audit/retention/compliance, D observability, E scale and deployment, F
agent/MCP extension; see `docs/STATUS.md`). Phase A (ADR 0025), service monitoring, which
replaced phase D, (ADR 0026), phase B (ADR 0027), phase C (ADR 0028), phase E (ADR 0029) and phase F (ADR 0030) are done — the roadmap is complete. Work outside that
roadmap still needs the user's explicit request. Do not add a service unless its purpose,
resource cost, and phase are documented.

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
password; `POST /api/v1/auth/password` changes a password; `GET`/`POST`/`PATCH /api/v1/users`
is admin member management (role change, deactivation). Teams (ADR 0025): `/api/v1/teams`
owns projects via `projects.team_id`; developers may only change their own team's services
(`service.authorize_team_use`), and suspended organizations or deactivated members are refused
on every request in `api/dependencies.py`. Login failures all return the same `401 invalid_credentials`. Outside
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
# Live specs: ./deploy/scripts/e2e-stack.sh (disposable DB), then
# VERIDEPLOY_LIVE_E2E=1 VERIDEPLOY_E2E_BASE_URL=http://127.0.0.1:5199 npx playwright test e2e/admin-capabilities.spec.ts
```

To point the dev portal at the API running in kind:
`VERIDEPLOY_API_TARGET=http://127.0.0.1:30080 npm run dev`

### Worker, load test and HA (ADR 0029)

```bash
VERIDEPLOY_JOB_DISPATCH=worker PYTHONPATH=apps/api/src .venv/bin/python -m verideploy.worker
.venv/bin/python deploy/scripts/load_test.py --base-url http://127.0.0.1:8000 --org <org> --email <email> --password <pw>
kubectl kustomize deploy/kustomize/overlays/ha   # PostgreSQL, 2 API replicas, worker, PDB
helm lint deploy/helm/verideploy --set secrets.values.database-url=... --set secrets.values.oidc-hs256-secret=...
```

The worker needs the source tree on `PYTHONPATH` (the installed package cannot find
`migrations/`). Job claims are one conditional UPDATE in `jobs.py`; never read-then-write job
status. Migrations take a PostgreSQL advisory lock in `migrations/env.py`.

### Demo company

```bash
.venv/bin/python deploy/scripts/seed_demo_company.py [--live] [--recover]
```

Seeds the fictional Brightpath Commerce (org `brightpath`, password `Brightpath@Demo2026`,
12 members in every role, 4 teams, 10 services, 24 h of telemetry) through the public API of a
development server; see `docs/operations/DEMO-COMPANY.md`. `apps/api/tests/test_demo_company.py`
runs it against the test app, so API changes that break it fail the suite.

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
hash router (`#/`, `#/inbox`, `#/releases` (`?status=&team=&workload=`), `#/releases/:id`,
`#/compare?a=&b=`, `#/compliance`, `#/system`, `#/services` (catalog), `#/monitoring`,
`#/monitoring/:workloadId`, `#/teams`,
`#/teams/:id`, `#/audit`, `#/runtime`, `#/members`, `#/organizations`, `#/settings`);
`App.tsx` owns session, theme and summary data (status counts, five recent releases, recent
activity, inbox count); Releases and Audit log fetch their own server pages
(`domain/queries.py`, `X-Total-Count`), and renders the shell (sidebar, top bar,
`components/Shell.tsx` scenario/account menus and toasts) around `pages/*`. `api.ts` is the
single API client boundary and sends `Authorization: Bearer` from the stored `TenantContext`.
Delivery controls (ADR 0031): `delivery.ts` mirrors the API's rollout transitions and
`serviceProfile.ts` mirrors `evaluate_workload_profile`; change them with the server rules.
The portal never creates releases or uploads evidence (CI does), and never marks a deployment
synced or verified (Argo CD does).
The guided tour (`tour.ts`, `components/Tour.tsx`) points at `data-tour` attributes on the shell;
keep them when changing the sidebar or top bar (`docs/ux/DESIGN-SYSTEM.md`, Guided Tour).
Shared primitives live in `components/ui.tsx`; formatting in `format.ts` — use
`parseApiDate`/`formatDateTime` for API timestamps, which are UTC without an offset.

Playwright specs write into `docs/evidence/screenshots/`; restore those files with
`git checkout` after ad-hoc runs unless you are doing a proof run.

Vitest `globals` is NOT enabled, so Testing Library auto-cleanup does not register — a test
file with more than one `render` must call `cleanup()` in its own `afterEach`. Before
calling portal UI work done, check `docs/ux/FRONTEND-QUALITY-STANDARD.md` — async views need
loading/empty/partial/stale/error/success states, and destructive/approval/promotion/rollback
actions need consequence-aware confirmation.

### Two-step sign-in (ADR 0033)

TOTP in `security/totp.py`, AES-GCM sealing in `security/secret_box.py`, flows in
`domain/mfa.py`. Sessions carry `amr`; `api/dependencies.assert_identity_active(...,
bearer=True)` refuses password-only sessions for enrolled members and, when
`tenant_controls.require_mfa` is on, limits unenrolled members to `MFA_ENROLLMENT_PATHS`. Keep
`amr` flowing through any new token you issue (MCP tokens and exchanges already do). Enabling
returns a new session because the old one stops working; the portal must swap it at once.
Tests compute codes with `totp.code_at(secret, totp.current_step() + offset)`.

### MCP authorization and agent safety (ADR 0030)

MCP tokens (`/auth/mcp-token`) have audience `verideploy-mcp`; the API refuses them. Live MCP
tools reach the API only by `/auth/token-exchange` (viewer role, `act` claim) in
`demo_workloads/mcp_server.py` (`ControlPlane`); never forward a user's token. The agent picks
tools from request fields only, calls only `TOOL_POLICY` tools declared read-only, screens for
injection and guards model output; `python -m verideploy.demo_workloads.redteam` must stay
all-pass. Errors raised inside an MCP `Client` session come out as ExceptionGroups, so the
agent returns failures from `_call` instead of raising inside the session.

### Audit chain, retention and compliance (ADR 0028)

Audit events are written unsealed and sealed into a per-organization hash chain by
`governance.seal_chain`, run by the background loop (`VERIDEPLOY_BACKGROUND_ENABLED`; off in
tests) and before every verify or export. The hash formula in `security/audit_chain.py` is
frozen at version 1: never change what it hashes without a new version. Retention prunes raw
reports but must keep the payload keys `domain/policy.py` reads. Legal-hold fields stay off
`ReleaseRead` so evidence-bundle hashes are stable. Compliance controls combine rule results
with `domain/platform_checks.py` (ADR 0032); use `governance.check_chain` there, never
`verify_chain`, so viewing a report writes no audit event.

### Service monitoring (ADR 0026)

`observability/http_metrics.py` is the standard-library metrics middleware mounted in all three
processes. `monitoring_collector.py` probes and scrapes allowlisted targets from a background
thread started in `main.py`'s lifespan (`VERIDEPLOY_MONITORING_ENABLED`; tests set it to
false and call `collect_once` with an `httpx.MockTransport`). `domain/monitoring.py` holds
per-minute rollups, objectives, release-attributed alerts and queries. Monitoring URLs are a
server-side request path: keep `VERIDEPLOY_MONITORING_ALLOWED_HOSTS` narrow. Chart colors come
from `--chart-series`, validated separately from the brand color.

## Documentation map

`docs/README.md` is the full documentation index. Notable entries: `docs/decisions/` (ADRs —
ADR 0019 freezes features, ADR 0020 documents the agent/MCP extension boundary),
`docs/evidence/EVIDENCE-INDEX.md` (proof retention), `docs/operations/` (demo runbooks, backup
procedures), `docs/security/` (threat model), `docs/learning/LEARNING-LOG.md` (student
sign-off tracking — not something to edit on Claude's own initiative; it records Harish's own
understanding).
