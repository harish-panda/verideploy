# Evidence Index

Do not commit secrets, unnecessary raw data, or very large generated files.

| ID | Phase | Claim | Type | Location | Date | Status |
| --- | --- | --- | --- | --- | --- | --- |
| E-0001 | 0 | Codex repository foundation exists | Git commit | `b6407c6` | 2026-09-12 | Done |
| E-0002 | 0 | Phase 0 requirements, architecture and plans are complete | Git commit | `c309522` | 2026-09-12 | Done |
| E-0101 | 1 | Initial control-plane policy and tenant-isolation tests pass | Pytest/coverage | 7 passed; 98% statement coverage | 2026-09-12 | Done |
| E-0102 | 1 | Local presentation database survives a backup/restore round trip | Pytest | `test_db_admin.py` | 2026-09-12 | Done |
| E-0103 | 1 | API contract, conflict, validation, policy and isolation matrix passes | Pytest/coverage | 33 passed; 96% statement coverage | 2026-09-12 | Done |
| E-0104 | 1 | Schema upgrades, matches models, downgrades and upgrades again | Alembic/Pytest | `test_migrations.py`; revision `0001_initial_schema` | 2026-09-12 | Done |
| E-0105 | 1 | Stale decisions are invalidated and unchanged evidence is evaluated once | Pytest | `test_lifecycle.py`, `test_release_flow.py`; 46 passed | 2026-09-12 | Done |
| E-0106 | 1 | Identical and concurrent release retries create one resource | Pytest | `test_api_contract.py`; concurrency case repeated 5 times; 50 passed | 2026-09-12 | Done |
| E-0107 | 1 | Signed identity claims and endpoint roles fail closed | Pytest | `test_auth.py`; 59 passed | 2026-09-12 | Done |
| E-0108 | 1 | Evaluation work persists success or redacted failure state | Pytest | `test_jobs.py`; 63 passed | 2026-09-12 | Done |
| E-0109 | 1 | PostgreSQL 17 matches models and completes an isolated release flow | Pytest/PostgreSQL | `test_postgres_integration.py`; 1 passed | 2026-09-12 | Done |
| E-0110 | 1 | Portal renders explainable decisions at desktop and mobile widths | React/Playwright | 2 component tests; 4 Chrome UI tests; 1 live Chrome test; `screenshots/` | 2026-09-12 | Done |
| E-0111 | 1 | Phase 1 API contract and engineering exit proof are retained | OpenAPI/verification | `openapi-phase1.json`; `PHASE-1-VERIFICATION.md` | 2026-09-12 | Done |
| E-0112 | 1 | Branded Bento Box portal is readable in light and dark modes with platform-sized fields and an explainable release pipeline | Playwright/visual proof | 4 Chrome UI tests; `screenshots/phase1-bento-dark.png`; `screenshots/phase1-bento-light.png`; `screenshots/phase1-onboarding-dark.png`; `screenshots/phase1-onboarding-light.png` | 2026-09-12 | Done |
| E-0201 | 2 | Syft CycloneDX reports are validated, hashed and bound to immutable release digests | Pytest | `test_supply_chain_sbom.py`; 12 cases; migration `0005_supply_chain_evidence` | 2026-09-13 | Done |
| E-0202 | 2 | Trivy, Gitleaks, Cosign and SLSA reports are normalized with safe metadata and tenant-scoped persistence | Pytest | `test_supply_chain_reports.py`; 17 cases | 2026-09-13 | Done |
| E-0203 | 2 | Unsafe supply-chain conditions produce explainable blocked decisions and safe evidence bundles are deterministic | Pytest/API | `test_supply_chain_reports.py`; policy and bundle cases | 2026-09-13 | Done |
| E-0204 | 2 | CI builds the release image and runs the read-only scanner and policy contract suite | GitHub Actions workflow | `.github/workflows/ci.yml`; live run pending | 2026-09-13 | In progress |
| E-0301 | 3 | Approved releases alone can create tenant-scoped deployments with deterministic digest-pinned manifests | Pytest/API | `test_deployments.py`; migration `0006_deployments`; 8 deployment cases | 2026-09-13 | Done |
| E-0302 | 3 | Resource-limited kind delivery renders, loads, rolls out and persists local data | kind/Kubernetes | `deploy/scripts/kind-up.sh`, `kind-load.sh`, `apply-local.sh`; `verify-local.sh`; PVC Bound; rollout `1/1` | 2026-09-13 | Done |
| E-0303 | 3 | Runtime checks and Prometheus metrics expose healthy or degraded delivery state for portal review | Pytest/API/Kubernetes | deployment verification tests; `/metrics`; portal `DeliveryPanel`; local readiness probe | 2026-09-13 | Done |
| E-0304 | 3 | Pinned Argo CD non-HA presentation profile reconciles the private GitHub source through least-privilege access | kind/Kubernetes/GitHub | Argo CD v3.5.2; seven ready pods; HTTPS health `200`; revision `f9b7de0` `Synced`, `Healthy`, `Succeeded` | 2026-09-13 | Done |
| E-0305 | 3 | Final-report transcript retains rollout, PVC, readiness and label-free metrics proof | Kubernetes/curl | `PHASE-3-KUBERNETES-PROOF.md`; Deployment `1/1`; PVC `Bound`; readiness `200`; metrics captured | 2026-09-13 | Done |
| E-0401 | 4 | Safe SLO evidence promotes a canary while failed SLO evidence aborts and supports rollback with an append-only event trail | Pytest/API/browser | `test_progressive_rollouts.py`; migration `0007_progressive_rollouts`; `phase4-canary-promoted.png`; `phase4-canary-aborted.png` | 2026-09-13 | Done |
| E-0402 | 4 | Manual production promotion enforces approver RBAC and separation of duties | Pytest/API | developer denied; creator denied; separate approver promoted | 2026-09-13 | Done |
| E-0403 | 4 | Pinned Argo Rollouts controller and CRDs run locally; canary and blue-green examples reach `2/2` Available | kind/Kubernetes | controller v1.10.0 `1/1`; server-side manifest validation; two live Rollouts | 2026-09-13 | Done |
| E-0404 | 4 | Phase 4 resource budget allows rollout surge without removing container limits | Kubernetes incident proof | initial quota denial; corrected 2 GiB/12-pod quota; API rollout and migration `0007` healthy | 2026-09-13 | Done |
| E-0405 | 4 | Portal communicates promoted and aborted rollout outcomes without relying on color | React/Playwright | 4 component tests; 5 Chrome tests; promoted and aborted screenshots | 2026-09-13 | Done |
| E-0501 | 5 | Three typed workload profiles share one release lifecycle | API/Pytest | `test_agentic_tenancy.py`; application, AI agent and MCP samples | 2026-09-13 | Done |
| E-0502 | 5 | Unsafe agent authority, memory and MCP authorization fail with named remediation | Policy/Pytest | `phase5-workload-v1`; safe, blocked and warning cases | 2026-09-13 | Done |
| E-0503 | 5 | Tenant quotas, RBAC, workload isolation and retention preview fail closed | API/Pytest | `test_agentic_tenancy.py`; explainable `403`, `404` and `409` outcomes | 2026-09-13 | Done |
| E-0504 | 5 | PostgreSQL provides a second tenant boundary for a non-owner role | PostgreSQL/RLS | migration `0008`; 2 disposable integration tests passed | 2026-09-13 | Done |
| E-0505 | 5 | Portal explains application, AI-agent and MCP workload security contracts | React/Playwright | 5 component tests; production build; 5 live Chrome tests; `phase5-ai-agent.png`; `phase5-mcp-server.png` | 2026-09-13 | Done |
| E-0506 | 5 | Existing Compose data was preserved while adopting migrations through Phase 5 | PostgreSQL/backup | schema matched `0001`; backup retained under `.local/backups/`; live revision `0008_agentic_tenant_hardening` | 2026-09-13 | Done |
| E-0601 | 6 | One fail-closed command reproduces the final API, portal, Kubernetes, GitOps, PostgreSQL RLS and repository-hygiene gates | Automated proof | `deploy/scripts/final-proof.sh`; `FINAL-VERIFICATION.md`; 133 API tests; 96% coverage; 6 portal component tests; 5 live browser scenarios | 2026-09-14 | Done |
| E-0602 | 6 | Final academic content distinguishes implemented behavior, verified results, limitations and future scope | Report/review pack | `docs/report/FINAL-REPORT-CONTENT.md`; `docs/LIMITATIONS.md`; `docs/viva/VIVA-GUIDE.md` | 2026-09-13 | Done |
| E-0603 | 6 | The final demonstration has an eight-minute primary path and failure-recovery path | Demo runbook | `docs/operations/FINAL-DEMO.md`; backup recording shot list included | 2026-09-13 | Done |
| E-0604 | 6 | A reviewer can reproduce, inspect and safely stop the local profiles | Operations guide | `docs/operations/SETUP-AND-CLEANUP.md`; destructive cleanup is explicitly separated | 2026-09-13 | Done |
| E-0605 | 6 | Final presentation content and editable Figma Slides options communicate the verified architecture and results | Presentation | `docs/presentation/FINAL-PRESENTATION-CONTENT.md`; Figma Slides options generated for Harish's team | 2026-09-13 | Done |
| E-0606 | 6 | System context, release sequence, state, data, deployment and schedule views cover the required visual proof | Mermaid diagrams | `docs/diagrams/` | 2026-09-13 | Done |
| E-0607 | 6 | Cloud API, bounded agent and MCP server run as separate Compose and Kubernetes processes; the agent discovers and calls a read-only MCP tool | Docker/Kubernetes/MCP/browser | `THREE-WORKLOAD-PROOF.md`; `demo-three-workloads.sh`; `verify-demo-workloads.sh`; 3 Deployments `1/1`; MCP `2026-07-28`; `screenshots/phase6-three-workloads.png` | 2026-09-14 | Done |
| E-0701 | E | Two API replicas and a worker on PostgreSQL sustain about 500 req/s at 0% errors; a killed worker loses no jobs; no job runs twice across 4,927 jobs; concurrent startup migrates once | Load/recovery | `LOAD-TEST.md`; `deploy/scripts/load_test.py`; `test_worker.py`; ADR 0029 | 2026-09-30 | Done |
| E-0801 | F | The agent resists 22 red-team attacks (question and tool-data injection, compromised model, mutating and re-declared tools, missing token); MCP tokens are audience-bound and exchanged, never passed through | Red team/API/live | `AGENT-RED-TEAM.md`; `test_mcp_security.py`; ADR 0030 | 2026-09-30 | Done |
| E-0901 | All | The seven-gate proof passes on the post-freeze build: 272 API tests (96 percent), 71 portal tests, manifests, live kind cluster with the new image and migration 0014, Argo CD Synced/Healthy, PostgreSQL RLS, hygiene; 17 Playwright tests pass against the cluster | Proof/kind/browser | `FINAL-VERIFICATION.md` (Post-Freeze Roadmap Proof); `final-proof.sh`; regenerated `screenshots/` | 2026-10-02 | Done |
| E-0902 | All | Twenty-four full-page portal figures for the report appendix, captured from the seeded demo company on a disposable stack | Playwright/visual proof | `screenshots/report/`; `apps/portal/e2e/report-screenshots.spec.ts`; `docs/report/CONCLUSION-AND-APPENDICES.md` | 2026-10-22 | Done |

Capture tests, CI runs, SBOM and scan reports, signatures, policies, screenshots, diagrams, deployment and rollback timelines, metrics, isolation tests, resource observations, and demo recordings.
