# Learning Log

This is a living record. A concept is marked complete only after Harish implements, operates or explains it—not because code exists.

## Phase 1

### L-01 Repository and Quality Workflow

- **Status:** In progress — Harish ran lint, formatting and tests successfully
- **Purpose:** Understand Git status, focused commits, linting, formatting, tests and evidence.
- **Files:** `AGENTS.md`, `pyproject.toml`, `.github/workflows/ci.yml`
- **Practice:** Run all checks, inspect one failure, fix it and explain the CI sequence.

### L-02 FastAPI Request Flow

- **Status:** In progress — Harish created a tenant through HTTP and reproduced a duplicate conflict
- **Purpose:** Trace a request from route through validation, identity dependency, service, database and response schema.
- **Files:** `apps/api/src/verideploy/api/`, `schemas.py`, `domain/service.py`
- **Practice:** Trace `POST /api/v1/releases` and explain every boundary.
- **Observed failure:** Duplicate tenant slug originally produced an unhandled `500`; the regression now returns an explainable `409` after transaction rollback.

### L-03 Tenant Isolation

- **Status:** Ready to learn
- **Purpose:** Understand why object IDs do not authorize access and how tenant filters prevent leakage.
- **Files:** `api/dependencies.py`, `domain/service.py`, `tests/test_tenant_isolation.py`
- **Practice:** Add a negative isolation test for another tenant-owned resource.

### L-04 Evidence and Policy Decisions

- **Status:** Ready to learn
- **Purpose:** Understand deterministic rules, fail-closed evidence and explainable remediation.
- **Files:** `domain/policy.py`, `tests/test_release_flow.py`
- **Practice:** Add one small policy rule and its approved/blocked tests.

### L-05 Local Persistence and Recovery

- **Status:** Ready to learn
- **Purpose:** Understand SQLite persistence, Docker/PostgreSQL differences and safe presentation recovery.
- **Files:** `database.py`, `db_admin.py`, `docs/operations/LOCAL-DATA-AND-BACKUP.md`
- **Practice:** Create a named backup, change test data, restore it and verify the result.

### L-06 Versioned Database Migrations

- **Status:** Ready to learn — implementation and migration tests exist
- **Purpose:** Distinguish models, schema, data, migrations, backups and revision stamps.
- **Files:** `alembic.ini`, `migrations/`, `verideploy/migrations.py`, `test_migrations.py`
- **Observed transition:** The pre-Alembic local database matched model metadata, was backed up and then stamped at `0001_initial_schema` without recreating its tables.
- **Practice:** Run `alembic current`, inspect history, migrate a temporary database down to base and back to head, then explain why stamping is not the same as upgrading.

### L-07 Release Lifecycle and Idempotent Evaluation

- **Status:** Ready to learn - implementation and tests exist
- **Purpose:** Understand legal state transitions, why changed evidence makes a decision stale, and why retries must not create duplicate decisions.
- **Files:** `domain/lifecycle.py`, `domain/service.py`, `migrations/versions/0002_evidence_revision.py`, `test_lifecycle.py`, `test_release_flow.py`
- **Practice:** Evaluate a safe release twice, verify the decision ID is unchanged, replace vulnerability evidence, and explain why the release returns to `evidence_pending`.

### L-08 Request Idempotency and Concurrency

- **Status:** Ready to learn - release-create implementation and tests exist
- **Purpose:** Understand why network and CI retries can duplicate mutations, how a request fingerprint differs from a resource uniqueness rule, and why both records must commit atomically.
- **Files:** `domain/models.py`, `domain/service.py`, `api/routes.py`, `migrations/versions/0003_release_idempotency.py`, `test_api_contract.py`
- **Practice:** Send the same release request twice with one `Idempotency-Key`, then reuse that key with a changed digest and explain the two outcomes.

### L-09 OIDC Claims and RBAC

- **Status:** Ready to learn - local signed-token adapter and endpoint RBAC exist
- **Purpose:** Separate authentication from authorization and understand signature, issuer, audience, expiry, subject, tenant and role validation.
- **Files:** `security/tokens.py`, `api/dependencies.py`, `api/routes.py`, `test_auth.py`
- **Practice:** Compare a developer token with a viewer token, alter one signed claim, and explain why the request fails before domain code runs.

### L-10 Durable Background Work

- **Status:** Ready to learn - durable job model, runner and local dispatcher exist
- **Purpose:** Understand why long-running work leaves the HTTP request, why job state belongs in the database, and why worker failures must not leak exception details.
- **Files:** `jobs.py`, `domain/models.py`, `domain/service.py`, `migrations/versions/0004_background_jobs.py`, `test_jobs.py`
- **Practice:** Queue an evaluation, inspect its completed record, force the tested failure path, and explain how a future Redis adapter can call the same runner.

### L-11 Portal and End-to-End Proof

- **Status:** Ready for Harish review - implementation and live browser proof exist
- **Purpose:** Trace a user action across React, typed API calls, FastAPI, persistence, background work, policy and the audit trail.
- **Files:** `apps/portal/`, `test_postgres_integration.py`, `docs/evidence/PHASE-1-VERIFICATION.md`, `docs/ux/DESIGN-SYSTEM.md`
- **Practice:** Run one safe and one blocked release from the portal, switch and reload both themes, identify the network calls, and explain how Artifact, Evidence, Policy and Promotion map to stored evidence, decisions and audit events.

## Phase 2

### L-12 Scanner Reports and Artifact Binding

- **Status:** In progress - implementation and tests exist
- **Purpose:** Understand why a scanner report is not trustworthy until its producer metadata, canonical hash and subject digest are validated.
- **Files:** `apps/api/src/verideploy/supply_chain/normalizers.py`, `apps/api/src/verideploy/schemas.py`, `apps/api/src/verideploy/domain/models.py`, `apps/api/tests/test_supply_chain_sbom.py`, `apps/api/tests/test_supply_chain_reports.py`
- **Practice:** Submit one valid and one mismatched-digest report for each scanner endpoint and explain which validation boundary rejects it.

### L-13 Versioned Supply-Chain Policy

- **Status:** In progress - implementation and tests exist
- **Purpose:** Trace normalized evidence into deterministic rule results and a blocked or approved release decision.
- **Files:** `apps/api/src/verideploy/domain/policy.py`, `apps/api/tests/test_supply_chain_reports.py`
- **Practice:** Change one fixture from safe to unsafe, evaluate the release, and explain the exact rule ID and remediation shown to the operator.

### L-14 CI Evidence and Cryptographic Proof

- **Status:** In progress - contract job exists; local producer run still needs to be captured
- **Purpose:** Understand how CI and local tools create SBOM, vulnerability, secret, signature and provenance evidence without storing private keys.
- **Files:** `.github/workflows/ci.yml`, `.syft.yaml`, `docs/operations/SUPPLY-CHAIN-CI.md`
- **Practice:** Read the supply-chain job line by line, identify its least-privilege permissions, run the local producer commands, and retain one evidence set.

## Phase 3

### L-15 Kubernetes Desired State and GitOps Reconciliation

- **Status:** In progress - kind, Kustomize and local image loading are proved; Argo CD v3.5.2 reconciled the private repository through a read-only deploy key and reported `Synced` and `Healthy`
- **Purpose:** Understand how an approved release becomes a digest-pinned desired state, how Kustomize composes an environment overlay, and how a GitOps controller reports sync without granting the portal cluster-admin access.
- **Files:** `deploy/kind/cluster.yaml`, `deploy/kustomize/`, `deploy/argocd/application.yaml`, `deploy/scripts/`
- **Practice:** Render the overlay, explain the namespace/quota/PVC/Deployment/Service relationship, load the local image into kind, and describe the difference between desired state, reconciliation and observed state.

### L-16 Runtime Verification and Resource-Conscious Operations

- **Status:** In progress - rollout, readiness, image-digest and telemetry checks are proved locally and their command output is retained for the final report
- **Purpose:** Understand why a successful Kubernetes rollout is not sufficient release evidence, how probes and resource requests protect a small cluster, and how degraded evidence supports safe recovery.
- **Files:** `apps/api/src/verideploy/domain/service.py`, `apps/api/src/verideploy/main.py`, `deploy/kustomize/base/deployment.yaml`, `deploy/scripts/verify-local.sh`, `deploy/scripts/rollback-local.sh`
- **Practice:** Run the verification script, explain each metric, intentionally fail a check through the API test fixture, and rehearse `kubectl rollout undo` followed by readiness verification.

## Phase 4

### L-17 Progressive Delivery Strategies

- **Status:** In progress - rolling, canary and blue-green definitions plus live Argo Rollouts resources exist
- **Purpose:** Explain how rolling replaces pods gradually, canary exposes a candidate to bounded traffic, and blue-green keeps preview and active stacks separate before a service switch.
- **Files:** `deploy/rollouts/`, `apps/api/src/verideploy/domain/service.py`, `docs/operations/PROGRESSIVE-DELIVERY.md`
- **Observed failure:** Client-side installation exceeded the CRD annotation limit; the pinned installer now uses server-side apply.
- **Practice:** Compare the three rendered strategies, identify their services and pauses, and explain why the first Argo Rollout deployment reaches steady state without running update steps.

### L-18 SLO Decisions, Approval and Recovery

- **Status:** In progress - safe promotion, failed-analysis abort, rollback and separation-of-duties tests pass
- **Purpose:** Understand why traffic promotion is a state machine driven by retained measurements, why too few samples fail closed, and why the release creator cannot approve production promotion.
- **Files:** `apps/api/tests/test_progressive_rollouts.py`, `migrations/versions/0007_progressive_rollouts.py`, `apps/portal/src/components/DeliveryPanel.tsx`
- **Practice:** Run the focused tests, explain each failed-check ID, pause and resume a rollout, then trace the analysis, rollout event and audit event created by a rollback.

### L-19 Kubernetes Resource Budgets During Rollouts

- **Status:** In progress - a real quota failure was diagnosed and corrected
- **Purpose:** Learn that rollout strategies temporarily run stable and candidate ReplicaSets, so namespace quota must include surge capacity without removing container limits.
- **Observed failure:** Four bounded demo pods consumed the Phase 3 1 GiB memory limit and blocked the API surge pod. The Phase 4 profile raises the namespace ceiling to 2 GiB and 12 pods while keeping per-container limits unchanged.
- **Practice:** Inspect `kubectl describe resourcequota`, calculate steady-state and surge limits, and explain why increasing only the quota is safer than removing workload limits.

## Phase 5

### L-20 Typed Agentic Workload Profiles

- **Status:** In progress - schemas, samples, portal and validation tests exist
- **Purpose:** Understand why container evidence cannot describe an agent's tool authority, memory or MCP authorization boundary.
- **Files:** `domain/workload_profiles.py`, `samples/workload-profiles/`, `WorkloadProfilePanel.tsx`
- **Practice:** Compare the three sample profiles, remove one required MCP field, observe `422`, then explain shape validation versus policy evaluation.

### L-21 Agent and MCP Release Policy

- **Status:** In progress - safe and unsafe policy cases pass
- **Purpose:** Trace declared tools, high-impact approval, memory, telemetry, OAuth audience/issuer, token passthrough, consent and task binding into named decision rules.
- **Files:** `domain/policy.py`, `test_agentic_tenancy.py`, `docs/operations/AGENTIC-WORKLOADS.md`
- **Practice:** Run one safe agent and one unsafe MCP release, identify every failed rule ID and explain why both still use the ordinary supply-chain lifecycle.

### L-22 Tenant Defense in Depth

- **Status:** In progress - quota, RBAC, isolation, retention preview and PostgreSQL RLS tests pass
- **Purpose:** Separate tenant identity, application filtering, resource limits and database-enforced row visibility.
- **Files:** `0008_agentic_tenant_hardening.py`, `test_postgres_integration.py`, `test_agentic_tenancy.py`
- **Observed safety decision:** Destructive retention and broad profile replacement were rejected. Phase 5 preserves evidence and existing configuration.
- **Observed migration recovery:** The Compose database predated Alembic. It was dumped to `.local/backups/compose-pre-phase5-20260913.dump`, verified against migration `0001`, stamped at that exact baseline, upgraded to `0008` and checked directly before the API proof continued.
- **Observed routing issue:** A host Uvicorn listener and Docker both exposed port 8000. The PostgreSQL browser proof pinned the portal proxy to Docker on `[::1]:8000` and then confirmed agent/MCP rows in PostgreSQL.
- **Practice:** Set a one-project quota, reproduce `409`, run the PostgreSQL RLS test and explain why the table owner must not be the production app role.

## Phase 6

### L-23 Reproducible Final Proof

- **Status:** Ready for Harish review - the seven-gate proof passes
- **Purpose:** Explain the difference between a feature claim, a test, live operational proof
  and a limitation.
- **Files:** `deploy/scripts/final-proof.sh`, `docs/evidence/FINAL-VERIFICATION.md`,
  `docs/evidence/EVIDENCE-INDEX.md`
- **Practice:** Run the final proof, explain why it checks the Kubernetes context first,
  identify which gates are unit, integration, browser and live-system evidence, and state
  what the result does not prove.

### L-24 Demo, Report and Viva Defense

- **Status:** Ready for Harish review - content pack exists; narration remains student-owned
- **Purpose:** Present the system as one evidence-to-outcome story without overstating
  deferred technology.
- **Files:** `docs/report/FINAL-REPORT-CONTENT.md`, `docs/operations/FINAL-DEMO.md`,
  `docs/viva/VIVA-GUIDE.md`, `docs/LIMITATIONS.md`
- **Practice:** Rehearse the eight-minute demo, answer ten randomly selected viva questions,
  record the backup video and explain why OPA, Kyverno, full observability, cloud deployment
  and physical tenant isolation remain future work.

### L-25 Agent-to-MCP Runtime

- **Status:** Ready for Harish review - Compose, Kubernetes, browser and protocol proof pass
- **Purpose:** Explain the difference between a workload profile, a running agent process,
  an MCP server, an MCP client, a tool result and optional LLM wording.
- **Files:** `apps/api/src/verideploy/demo_workloads/agent.py`,
  `apps/api/src/verideploy/demo_workloads/mcp_server.py`,
  `docs/operations/THREE-WORKLOAD-DEMO.md`, `deploy/kustomize/base/demo-workloads.yaml`
- **Practice:** Run `demo-three-workloads.sh`, identify the two discovered tools, explain why
  the MCP result remains authoritative, compare `deterministic-offline` with optional Ollama
  mode, and state why the local unauthenticated MCP endpoint must not be internet-exposed.
