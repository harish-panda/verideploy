# Architecture Baseline

## Style

VeriDeploy begins as a modular monolith with asynchronous workers. This reduces operations while preserving module boundaries that can later be extracted.

## Components

1. Web portal
2. FastAPI control plane
3. Background worker
4. PostgreSQL
5. Artifact/evidence storage
6. Vendor-isolated integration adapters
7. Resource-conscious local Kubernetes delivery environment

## Core Flow

`Submit release → request evidence → collect evidence → evaluate policy → explain decision → approve if required → deploy → verify runtime → promote or roll back → finalize audit report`

## Core Entities

Tenant, User, Membership, Role, Project, Workload, Environment, Release, Artifact, Evidence, Policy, PolicyVersion, RuleResult, ReleaseDecision, Approval, Deployment, VerificationResult, Rollback, AuditEvent, and EvidenceBundle.

## Security Baseline

- Every owned record carries a tenant identifier.
- Authorization occurs at service and query boundaries; selected database RLS adds defense in depth.
- Raw evidence retains hashes and provenance.
- Secrets are referenced, not stored in Git or ordinary logs.
- Release decisions are append-only; corrections create new versions.
- Administrative and approval actions are audited.

## Failure Handling

- Missing or stale mandatory evidence fails closed according to policy.
- Scanner outages are explicit unavailable states, never false passes.
- Jobs and webhooks are idempotent.
- Health timeouts stop promotion.
- Partial evidence is preserved for safe retry.
- Missing tenant context rejects access.

## Detailed Design

- `DATA-MODEL.md` — entities, tenant keys, isolation and retention
- `RELEASE-LIFECYCLE.md` — states, transitions, retries and concurrency
- `../diagrams/` — context, sequence, state, ER and timeline views
