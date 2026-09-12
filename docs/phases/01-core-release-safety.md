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
- [x] Risk-based API E2E contract and edge-case suite
- [x] Explainable uniqueness conflicts and regression tests
- [x] Dockerfile, PostgreSQL Compose service and initial CI
- [x] Persistent local SQLite profile and presentation backup/restore workflow
- [ ] Alembic migration baseline
- [ ] PostgreSQL integration validation
- [ ] OIDC-compatible authentication and role enforcement
- [ ] Release-transition and idempotency enforcement
- [ ] Background-worker interface
- [ ] Production-quality demonstration portal following the frontend quality standard
- [ ] Phase 1 learning outcomes practiced and recorded
- [ ] API snapshot, screenshots and evidence bundle

## Exit Criteria

A reviewer can submit two evidence sets, observe passing and blocked decisions, and verify tenant isolation and audit history.

## Proof

Tests, API snapshot, decision screenshots, isolation evidence, and audit records.

## Current Validation

Thirty-three tests pass with 96% statement coverage. Validation, conflicts, safe/warning/blocked policy decisions, missing/unavailable evidence, audit isolation, cross-tenant access and database recovery are automated. PostgreSQL/RLS, OIDC/RBAC, concurrency/idempotency and browser E2E remain tied to their upcoming implementations, so this is not yet the Phase 1 exit gate.
