# VeriDeploy

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/verideploy-logo-v3-dark.png">
    <img src="assets/brand/verideploy-logo-v3.png" alt="VeriDeploy logo" width="420">
  </picture>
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

Open `http://localhost:8000/docs` for the interactive API contract.

Accounts are per-organization users with scrypt-hashed passwords. There is no public sign-up:
a super admin (`platform_admin`) creates each organization and its first admin through
`POST /api/v1/organizations`, and organization admins add members through
`POST /api/v1/users`. `POST /api/v1/auth/login` exchanges an organization short name, email and
password for a signed HS256 bearer token carrying the stored role, and
`POST /api/v1/auth/password` changes a password.

**Default super admin (development only):**

| Organization | Email | Password |
| --- | --- | --- |
| `verideploy` | `admin@verideploy.local` | `VeriDeploy@Admin2026` |

It is created on first startup. Change the password under **Settings** after signing in.
Outside `development`, no default is used: set `VERIDEPLOY_BOOTSTRAP_ADMIN_PASSWORD`, and the API
refuses to start until `VERIDEPLOY_OIDC_HS256_SECRET` is changed. In `development`, protected
routes also still accept `X-Tenant-ID`, `X-Actor-ID` and `X-Role` headers for scripts and tests.
This is not an external identity provider; see ADR 0022 and
[ADR 0024](docs/decisions/0024-admin-created-organizations.md).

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

Open `http://localhost:5173`. The Vite development proxy connects to the API at
`127.0.0.1:8000`. Sign in with the default super admin above, create an organization under
**Organizations**, then sign in as that organization's admin; admins add teammates under
**Members**, create **Teams** and assign each project an owning team under **Services**
(ADR 0025). Developers can only release and deploy their own team's services. The portal has
routed pages for Overview, Inbox, Releases, each release, release comparison, Services,
Monitoring, Teams, each team, Compliance, System (super admins), the Runtime lab (live agent
questions over authorized MCP; ADR 0030), the Audit log (with integrity verification and
export; `python -m verideploy.security.audit_chain verify <export.json>` checks an export
offline),
the Runtime lab, Members, Organizations and Settings; demonstration scenarios are in the
top-bar **Run demo** menu and land in the signed-in developer's first team. **Monitoring**
shows how every released service performs against its objectives and recommends rolling
back a release that broke them (ADR 0026); admins can select **Monitor the runtime lab** to
watch the real API, agent and MCP processes. For Grafana as well, run
`docker compose --profile observability up` and open `http://127.0.0.1:3001`. The session token is kept in this browser and expires after one hour. To run the containerized PostgreSQL, API and production-built portal together, use `docker compose up --build` and open `http://127.0.0.1:3000`.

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

Live end-to-end specs drive the portal against a real API. Run them against the disposable
stack, which uses its own temporary database and never touches `.local/data`:

```bash
./deploy/scripts/e2e-stack.sh     # API, agent, MCP and portal on ports 8100-8102 and 5199
cd apps/portal && VERIDEPLOY_LIVE_E2E=1 VERIDEPLOY_E2E_BASE_URL=http://127.0.0.1:5199 \
  npx playwright test e2e/admin-capabilities.spec.ts
```

`admin-capabilities.spec.ts` proves what an organization admin can do in the portal: members,
roles and deactivation, teams, every release type, service ownership, legal hold, evidence
bundles, approving a teammate's rollout (never their own), monitoring, alerts, objectives, the
audit trail, compliance, organization policy and password change, registering services
(with the policy warnings), deploying an approved release, starting its canary, and pausing,
resuming, aborting and rolling back a rollout (ADR 0031).
