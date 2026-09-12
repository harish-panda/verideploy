# API End-to-End Test Matrix

## Test Boundary

These tests execute real HTTP requests through FastAPI routing, Pydantic validation, identity dependencies, domain services and a real isolated SQLite database. They are API end-to-end tests for the current Phase 1 process boundary. They do not yet prove browser behavior, PostgreSQL/RLS, OIDC, Redis workers, Kubernetes or external scanners.

## Covered Cases

| Area | Cases | Expected Result |
| --- | --- | --- |
| Health and contract | Liveness, readiness, OpenAPI path | `200`; documented contract present |
| Tenant input | Valid request; uppercase, too-short slug; too-short name | `201` or `422` |
| Tenant conflict | Repeated slug | Explainable `409`, never `500` |
| Identity context | Missing tenant/actor headers | `401` |
| Tenant existence | Unknown tenant | Non-leaking `404` |
| Project ownership | Valid tenant project; duplicate slug | `201` or tenant-specific `409` |
| Workload ownership | Project from another tenant | Non-leaking `404` |
| Release identity | Valid SHA/digest; malformed SHA; mutable/short digest | `201` or `422` |
| Release conflict | Same workload and artifact digest | Explainable `409` |
| Release retry | Same tenant, key and request | Original release with `Idempotency-Replayed: true` |
| Idempotency misuse | Same tenant and key with changed request | Explainable `409` |
| Concurrent retry | Two simultaneous requests with the same key | One release ID; one original and one replay |
| Evaluation job | Queue, complete and retrieve job | Tenant-scoped success with decision ID |
| Worker failure | Evaluation raises internal error | Durable failed state with redacted error code |
| Evidence schema | Missing, wrong-type or negative kind-specific values | `422` |
| Evidence update | Same release/kind submitted again | Replace singleton and audit change |
| Fail closed | Missing or unavailable mandatory evidence | `blocked` |
| Policy pass | Complete clean evidence | `approved` with all rules |
| Policy warning | High finding without critical finding | `warning` |
| Security failures | Critical vulnerability, secret, bad signature | `blocked` with named rule/remediation |
| Release isolation | Other tenant reads/evaluates release | Non-leaking `404` |
| Audit isolation | Tenant views only its events | No cross-tenant records |
| Persistence recovery | SQLite backup and restore | Original data recovered |

## Current Result

- 64 local tests passed; 1 PostgreSQL test skips unless its disposable database is enabled
- 96% statement coverage
- Ruff lint and format checks passed
- Concurrent retry case also passed five consecutive focused runs
- PostgreSQL 17 integration passed separately
- 2 portal component tests and 3 Playwright Chrome tests passed

Coverage is a signal, not proof of correctness. Assertions, boundary selection, mutation testing and integration environments determine test strength.

## Remaining Before Phase 1 Exit

- PostgreSQL row-level-security tests in the Phase 5 hardening environment
- OIDC token validation, expiry, issuer, audience and role tests
- Approval separation-of-duty tests
- Worker retry and poison-job tests when the Redis dispatcher is introduced
- Pagination, filtering and rate/size-limit tests when those contracts exist
- Full Compose smoke test after the portal image is published

## Test Maintenance Rule

Every API defect receives a failing regression test before or with the fix. Every new endpoint adds happy-path, validation, authorization, tenant-isolation, conflict/state and dependency-failure cases as applicable.
