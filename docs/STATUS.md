# Project Status

**Last updated:** 2026-09-12  
**Current phase:** Phase 1 — Core Release-Safety Vertical Slice
**Coding status:** In progress
**Development mode:** Learner-led pairing; Codex acts as senior engineer, teacher and reviewer
**Repository:** `main`, connected to `origin`

## Completed

- Final title selected.
- Repository initialized and connected to GitHub.
- Codex-oriented instructions and documentation structure added.
- Purpose, abstract, objectives, MVP, and demonstration defined.
- Roadmap and university timeline established.
- Requirements, scope, data model, lifecycle, threat model, API and portal contracts completed.
- Ten architecture decisions accepted.
- Resource, testing, evidence, risk and report plans completed.
- Five version-controlled diagrams completed.

## Phase 1 Completed So Far

- Python 3.12/FastAPI project and modular domain structure
- SQLAlchemy models for tenants, projects, workloads, releases, evidence, decisions, rules and audit events
- Development tenant/actor identity boundary
- Tenant-scoped project, workload, release, evidence, decision and audit APIs
- Deterministic Phase 1 policy with approved, warning and blocked outcomes
- Fail-closed missing evidence behavior and rule-level remediation
- Dockerfile, PostgreSQL Compose configuration and GitHub Actions CI
- Sixty-three passing tests with 96% statement coverage across APIs, identity, RBAC, policies, lifecycle, jobs, concurrency, isolation, recovery and migrations
- Duplicate tenant/project/release conflicts return explainable `409` responses instead of unhandled `500` errors
- Kind-specific evidence payload validation rejects missing, wrong-type and negative values
- Alembic initial schema with upgrade, parity, downgrade and re-upgrade validation
- Existing local database backed up, schema-checked and stamped at `0001_initial_schema`
- Evidence revisions invalidate stale decisions, and repeat evaluation reuses the decision for an unchanged evidence snapshot
- Release creation requires a tenant-scoped idempotency key; identical and concurrent retries reuse one release while mismatched reuse returns `409`
- OIDC-compatible bearer adapter validates signature, issuer, audience, expiry, subject, tenant and role; endpoint RBAC denies unauthorized mutations
- Durable evaluation jobs expose queued, running, succeeded and failed states; the local dispatcher redacts failure details and retains tenant-scoped status
- Persistent local SQLite data profile with tested backup and restore commands
- Initial transparent VeriDeploy brand logo added for the portal, README, report and presentation

## Remaining Phase 1 Work

- Minimal portal for the safe and blocked demonstrations
- OpenAPI snapshot, screenshots and final Phase 1 evidence
- PostgreSQL/RLS and browser E2E suites as those boundaries are implemented

## Blockers

- Formal college report template has not been provided as an editable document.

## Next Authorized Work

Continue the Phase 1 vertical slice; do not start Phase 2 scanner integrations.

## Phase 0 Result

Complete on 2026-09-12. The blueprint is ready for implementation and First Review preparation.
