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
