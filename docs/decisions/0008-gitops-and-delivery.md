# ADR 0008: Argo CD with Argo Rollouts

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

VeriDeploy writes approved desired state through a controlled Git change; Argo CD reconciles it. Argo Rollouts provides blue-green as the required progressive strategy and canary as a stretch goal. CI receives no cluster-admin credential.

## Consequences

Git provides review and rollback evidence while cluster pull-based reconciliation limits credential exposure. The demo must explain eventual consistency and prevent direct unsafe applies through Kyverno/RBAC.

