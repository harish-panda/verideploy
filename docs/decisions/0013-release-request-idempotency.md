# ADR 0013: Transactional Release Request Idempotency

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Require `Idempotency-Key` on release creation. Store the tenant, operation, key, canonical request hash and created release ID in the same database transaction as the release and audit event.

An identical retry returns the stored release. Reusing a key with a different request returns an explainable conflict. The database unique constraint on tenant, operation and key is the concurrency authority; an application-only pre-check is insufficient.

## Consequences

CI retries and user double-submissions do not create multiple release records. Artifact uniqueness remains a separate domain invariant. Idempotency records consume bounded storage and will require a retention policy after the semester MVP; they must not expire sooner than the maximum retry window.
