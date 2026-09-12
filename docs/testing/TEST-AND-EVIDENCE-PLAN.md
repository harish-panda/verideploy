# Test and Evidence Plan

## Test Layers

- Unit: domain states, policies, normalization and authorization decisions.
- Contract: OpenAPI, evidence schemas and integration adapters.
- Integration: PostgreSQL/RLS, workers, idempotency, scanners and OPA.
- Security: tenant isolation, RBAC, injection, replay, secret redaction and threat cases T01–T14.
- End-to-end: portal submission through decision, approval, deployment and audit.
- Delivery: rolling/blue-green/canary behavior, health failure and rollback.
- Recovery: worker restart, duplicate callback, unavailable scanner, cluster restart and partial evidence.

## Primary Experiments

Safe baseline; committed secret; critical vulnerability; unsigned/tampered digest; stale/missing evidence; over-privileged agent/MCP; cross-tenant access; insecure Kubernetes manifest; unhealthy rollout.

## Measures

Unsafe-scenario block rate, clean-baseline pass rate, tenant-isolation negative-test pass rate, evidence trace completeness, decision time, deployment overhead and rollback/recovery time. Results are bounded to the controlled laptop experiment.

## Evidence Convention

Use `E-<phase>-<number>` and record claim, command/scenario, timestamp, commit, tool version, result, artifact location and redactions in `docs/evidence/EVIDENCE-INDEX.md`. Screenshots support but never replace machine-readable output.

