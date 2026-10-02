# Implemented Modules

VeriDeploy is a modular monolith. The modules are logical boundaries in one API and portal,
not independently deployed microservices.

## 1. Identity, Tenancy and Access

**Purpose:** Identify the actor and tenant, authorize operations and prevent cross-tenant
data access.

**Features:** Tenant users with scrypt-hashed passwords, sign-in that issues signed local
bearer claims, tenant-admin member management (add, change role, deactivate), super-admin
organization suspension checked on every request, role checks, tenant context, ownership
filters, tenant quotas, non-leaking not-found behavior and PostgreSQL row-level-security proof.

## 1a. Teams and Service Ownership (ADR 0025)

**Purpose:** Let many teams share one organization while each team can change only its own
services, and let a central group govern them all.

**Features:** Teams with maintainer and member roles, a member directory, projects with an
owning team or shared status, developer-only ownership enforcement on every write path with
audited refusals, an organization policy that forbids shared projects, a project catalog
with each workload's latest release, and a Kubernetes namespace per team.

**Boundary:** `domain/teams.py` owns team, membership and catalog operations;
`service.authorize_team_use` is the single ownership check that release, evidence,
deployment and rollout writes call. CI service accounts are organization-wide.

## 2. Project and Workload Registry

**Purpose:** Describe what will be released and who owns it.

**Features:** Tenant-scoped projects; application, AI-agent and MCP-server workload types;
versioned profiles; declared capabilities, tools, endpoints, scopes, secrets and memory
requirements.

## 3. Release Orchestration

**Purpose:** Preserve one traceable release case from artifact registration to outcome.

**Features:** Idempotent creation, immutable digest binding, explicit lifecycle transitions,
evidence revision tracking, approval state, deployment eligibility and audit events.

## 4. Evidence Collection and Normalization

**Purpose:** Convert different producer formats into comparable policy inputs without losing
their origin or artifact binding.

**Features:** Schema validation, canonical hashes, raw-report retention and normalizers for
CycloneDX, Trivy, Gitleaks, Cosign and SLSA-compatible reports.

**Boundary:** VeriDeploy currently ingests and validates reports. CI or local tools run the
evidence producers.

## 5. Supply-Chain Security

**Purpose:** Determine whether the requested artifact has sufficient software supply-chain
evidence.

**Features:** SBOM presence, vulnerability severity and fixability, secret-finding redaction,
signature verification, signer identity, provenance builder and subject checks.

## 6. Policy and Decision Engine

**Purpose:** Produce a deterministic, explainable allow, warn or block result.

**Features:** Versioned rule packs, stable rule ordering, fail-closed required evidence,
workload-specific agent/MCP checks, named remediation and decision reuse for unchanged
evidence.

**Boundary:** Rules are implemented in Python. OPA/Rego and Kyverno are future extensions.

## 7. Approval and Separation of Duties

**Purpose:** Require accountable human authority for sensitive production changes.

**Features:** Role-protected promotion, creator-versus-approver separation, explicit reasons
and audited state transitions.

## 8. Deployment and GitOps

**Purpose:** Convert only a current approved decision into digest-pinned desired state.

**Features:** Deterministic manifests, Kustomize overlays, kind delivery, Argo CD
reconciliation, readiness checks, observed-digest verification and rollback commands.

## 9. Progressive Delivery

**Purpose:** Reduce the blast radius of a technically approved but operationally unsafe
release.

**Features:** Rolling, canary and blue-green strategies; error-rate, p95-latency,
availability and sample-count analysis; promotion, pause, resume, abort and rollback.

## 10. Runtime Verification and Metrics

**Purpose:** Compare declared success with observed deployment health.

**Features:** Rollout, readiness, digest and telemetry checks plus label-free,
Prometheus-compatible counters for releases, decisions, deployments and rollouts.

**Boundary:** Runtime verification checks a deployment once. Continuous monitoring after
release is module 10a.

## 10a. Release-Aware Service Monitoring (ADR 0026)

**Purpose:** Keep watching every released service against explicit objectives, and tie a
regression back to the release that caused it.

**Features:**
- Standard-library request and process metrics at `/metrics` in the API, agent and MCP
  server.
- A built-in collector that probes health URLs and scrapes metrics, with leases, restart
  detection and a host allowlist.
- Push ingestion for services, pipelines and demos.
- Per-minute rollups with merge-exact latency histograms and 7-day retention.
- Availability, p95 latency and error-rate objectives, with a 7-day error budget.
- Alerts that open, update and resolve on their own, recommend rollback when a deploy came
  first, are acknowledged, and are audited as `system:monitor`.
- Portal Monitoring and service pages with dependency-free SVG charts.

**Boundary:** `domain/monitoring.py` owns rollups, objectives, alerts and queries;
`monitoring_collector.py` owns outbound requests. Prometheus and Grafana are an optional
compose profile reading the same endpoints. OpenTelemetry and Loki are not installed.

## 10b. Audit Integrity, Retention and Compliance (ADR 0028)

**Purpose:** Make the audit trail tamper-evident and exportable, keep evidence only as long as
needed without losing explainability, and show which framework controls releases support.

**Features:** A per-organization audit hash chain sealed in the background, API and portal
verification that names each problem, JSON and CSV export with an offline verifier, legal
holds on releases, evidence pruning that keeps hashes and policy inputs, and NIST SSDF, SOC 2
and EU CRA control status per team.

**Boundary:** `security/audit_chain.py` owns the frozen hash formula and offline check;
`domain/governance.py` owns sealing, verification, export, holds and retention;
`domain/compliance.py` owns the indicative control mapping; `domain/platform_checks.py` adds
evidence from how the organization runs VeriDeploy (audit chain, retention, separation of
duties, access revocation, privileged access, ownership, monitoring, alert response, MFA) for
ISO 27001, PCI DSS, HIPAA and the AI governance view (ADR 0032).

## 10c. Jobs, Worker and Platform Operations (ADR 0029)

**Purpose:** Run background work safely across several processes and show operators how the
platform is doing.

**Features:** Atomic job claims, stuck-job recovery with bounded retries, a shared maintenance
cycle, a separate worker process with graceful shutdown, advisory-locked migrations, process
heartbeats, a super-admin System view and queue and sealing gauges.

**Boundary:** `jobs.py` owns claims and recovery, `maintenance.py` the cycle, `worker.py` the
process, and `domain/system.py` the counts-only status view. The HA overlay and Helm chart live
under `deploy/`.

## 11. Portal, Reports and Audit

**Purpose:** Let a reviewer understand why a release proceeded or stopped.

**Features:** Responsive light/dark portal, release timeline, evidence and rule views,
workload profiles, rollout outcomes, tenant context, audit history and retained screenshots.

## 12. Operations, Recovery and Proof

**Purpose:** Make the project reproducible and presentation-safe.

**Features:** SQLite backup/restore, Docker Compose and kind profiles, install/verify/rollback
scripts, a fail-closed final proof gate, evidence index, demo runbook, report source and viva
guide.

## 13. Runnable Agent and MCP Demonstration

**Purpose:** Prove that application, agent and MCP support is more than stored profile
metadata.

**Features:** Separate control-plane, release-advisor-agent and MCP-server processes; official
MCP v2 Streamable HTTP transport; tool discovery; structured read-only tool calls; safe and
blocked recommendations; optional Ollama explanation; Docker Compose and Kubernetes profiles;
portal health cards and execution trace.

**Boundary:** The agent is deterministic by default and cannot mutate releases or execute
arbitrary customer tools. Ollama is optional and not installed by the project.

**Authorization and safety (ADR 0030):** MCP-audience tokens (`/auth/mcp-token`), RFC 8693
token exchange for viewer-role delegation (`domain/delegation.py`), an SDK token verifier with
an optional required mode, three live read-only tools, and an agent with a read-only tool
allowlist, injection screening, fenced model input, an output guard and a red-team suite
(`demo_workloads/redteam.py`).

## Deliberately Deferred Modules

External OIDC, distributed workers, hosted scanner orchestration, full observability,
Terraform cloud deployment, automatic destructive retention and physical tenant isolation
remain future work. They are documented as extensions, not implied by the current module
names.
