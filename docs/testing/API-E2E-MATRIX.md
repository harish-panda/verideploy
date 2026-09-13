# API End-to-End Test Matrix

## Test Boundary

These tests execute real HTTP requests through FastAPI routing, Pydantic validation, identity dependencies, domain services and a real isolated SQLite database. They cover the Phase 1 control-plane boundary, Phase 2 supply-chain evidence, Phase 3 delivery, Phase 4 progressive decisions and Phase 5 agentic/tenant controls. Separate integration proof covers PostgreSQL RLS, Argo Rollouts and the Argo CD controller/UI in kind. Automated tests do not prove external scanner availability.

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
| Deployment authorization | Blocked, warning, stale or unevaluated release | `409 release_not_approved` |
| Deployment manifest | Approved digest, rolling strategy, bounded replicas | Deterministic digest-pinned manifest |
| GitOps sync | Sync an authorized deployment | `synced` state and revision timestamp |
| Runtime verification | Rollout, readiness, image digest and telemetry checks | `healthy` only when all pass |
| Degraded evidence | Failed readiness or digest mismatch | Checks retained; deployment `degraded` |
| Deployment isolation | Other tenant reads, syncs or verifies deployment | Non-leaking `404` |
| Progressive strategy | Canary and blue-green desired manifests | Argo Rollout with analysis and rollback window |
| Safe SLO analysis | All four thresholds pass | Automatic promotion to 100% candidate traffic |
| Unsafe SLO analysis | Error, latency, availability or sample threshold fails | Automatic abort with failed-check evidence |
| Rollout actions | Pause, resume, abort and rollback | Guarded transition plus operator event |
| Manual promotion | Developer, creator and separate approver | `403`, separation conflict, then promotion |
| Rollout isolation | Other tenant reads rollout ID | Non-leaking `404` |
| Workload profiles | Application, AI-agent and MCP schemas | Normalized typed profile or `422` |
| Agent authority | Read versus write/execute tools | High-impact operations require approval |
| Agent memory | Session/persistent, encryption, retention, data class | Unsafe persistent memory blocks release |
| MCP authorization | OAuth, audience, issuer and token forwarding | Remote weak auth or passthrough blocks release |
| MCP safety | Consent, task binding and protocol version | Unsafe settings block; legacy protocol warns |
| Workload isolation | Other tenant lists or guesses workload ID | Empty list or non-leaking `404` |
| Tenant controls | Viewer/developer/admin and resource quota | Read allowed; update RBAC; excess gets `409` |
| Retention | Tenant cutoff calculation | Read-only, tenant-scoped candidate counts |
| PostgreSQL RLS | Non-owner role with transaction tenant | Only matching tenant rows visible |

## Current Result

- 123 local tests passed; 2 PostgreSQL tests skip unless their disposable database is enabled
- 96% statement coverage
- Ruff lint and format checks passed
- Concurrent retry case also passed five consecutive focused runs
- 2 PostgreSQL 17 integration tests passed separately, including non-owner RLS
- 5 portal component tests passed
- 5 Playwright Chrome tests passed, including the live promoted, aborted and blocked flow against kind

Coverage is a signal, not proof of correctness. Assertions, boundary selection, mutation testing and integration environments determine test strength.

## Remaining Hardening After Phase 5

- Worker retry and poison-job tests when the Redis dispatcher is introduced
- Pagination, filtering and rate/size-limit tests when those contracts exist
- Full Compose smoke test after the portal image is published

## Test Maintenance Rule

Every API defect receives a failing regression test before or with the fix. Every new endpoint adds happy-path, validation, authorization, tenant-isolation, conflict/state and dependency-failure cases as applicable.
