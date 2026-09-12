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
- [x] Alembic migration baseline with upgrade/downgrade/parity test
- [x] PostgreSQL 17 migration, parity, decision-flow and isolation validation
- [x] OIDC-compatible authentication and role enforcement
- [x] Release-transition enforcement and idempotent evaluation per evidence revision
- [x] Release-create idempotency key and concurrent retry validation
- [x] Durable background evaluation interface with local dispatcher
- [x] Production-quality demonstration portal following the frontend quality standard
- [ ] Harish Phase 1 learning review and explanation sign-off
- [x] API snapshot, live screenshots and evidence bundle

## Exit Criteria

A reviewer can submit two evidence sets, observe passing and blocked decisions, and verify tenant isolation and audit history.

## Proof

Tests, API snapshot, decision screenshots, isolation evidence, and audit records.

## Current Validation

The Phase 1 engineering exit gate passed on 2026-09-12. Sixty-four local Python tests pass with 96% statement coverage; the PostgreSQL 17 integration test also passes when its disposable profile is enabled. Portal lint, component tests and strict production build pass. Three Chrome browser tests pass, including a live safe-and-blocked API flow, desktop keyboard focus and mobile layout. Harish's personal learning sign-off remains intentionally open because it requires his explanation, not generated code.
