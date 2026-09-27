# Implemented Modules

VeriDeploy is a modular monolith. The modules are logical boundaries in one API and portal,
not independently deployed microservices.

## 1. Identity, Tenancy and Access

**Purpose:** Identify the actor and tenant, authorize operations and prevent cross-tenant
data access.

**Features:** Tenant users with scrypt-hashed passwords, sign-up and sign-in that issue signed
local bearer claims, tenant-admin member management, role checks, tenant context, ownership
filters, tenant quotas, non-leaking not-found behavior and PostgreSQL row-level-security proof.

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

**Boundary:** The project exposes metrics but does not bundle Prometheus, Grafana,
OpenTelemetry or Loki services.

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

## Deliberately Deferred Modules

External OIDC, distributed workers, hosted scanner orchestration, full observability,
Terraform cloud deployment, automatic destructive retention and physical tenant isolation
remain future work. They are documented as extensions, not implied by the current module
names.
