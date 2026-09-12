# Phase 1 — Core Release-Safety Vertical Slice

## Goal

Accept a release, store evidence, evaluate policy, explain a decision, and record an audit trail.

## Deliverables

- [x] FastAPI project and modular domain structure
- [x] Tenant, project, workload, release, evidence, decision, rule and audit models
- [x] Tenant-scoped creation and inspection APIs
- [x] Synthetic evidence ingestion
- [x] Versioned deterministic policy contract
- [x] Approved, warning and blocked outcomes with remediation
- [x] Fail-closed missing evidence
- [x] Tenant-isolation and audit tests
- [x] Dockerfile, PostgreSQL Compose service and initial CI
- [x] Persistent local SQLite profile and presentation backup/restore workflow
- [ ] Alembic migration baseline
- [ ] PostgreSQL integration validation
- [ ] OIDC-compatible authentication and role enforcement
- [ ] Release-transition and idempotency enforcement
- [ ] Background-worker interface
- [ ] Minimal demonstration portal
- [ ] API snapshot, screenshots and evidence bundle

## Exit Criteria

A reviewer can submit two evidence sets, observe passing and blocked decisions, and verify tenant isolation and audit history.

## Proof

Tests, API snapshot, decision screenshots, isolation evidence, and audit records.

## Current Validation

Seven tests pass with 98% statement coverage. Safe, warning, blocked, missing-evidence, audit and cross-tenant scenarios are automated. This is an initial milestone, not the Phase 1 exit gate.
