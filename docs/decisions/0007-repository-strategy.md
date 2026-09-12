# ADR 0007: Two-Repository Target with Staged Start

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Keep platform source, sample workloads and local bootstrap together initially. Add a second GitOps environment repository when Argo CD work begins so approved configuration changes and rollback history are separated from application code.

## Consequences

One repository keeps early work simple; two repositories provide a credible promotion boundary. More repositories require added permissions and documentation, so additional splits are deferred.

