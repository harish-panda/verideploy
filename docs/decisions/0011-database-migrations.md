# ADR 0011: Alembic-Managed Schema Evolution

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Use Alembic as the only schema-evolution mechanism. Local Phase 1 startup upgrades to the current revision automatically for convenience. A later Kubernetes deployment will run migrations as a controlled pre-deployment job rather than from every application replica.

## Consequences

Schema history, upgrade and downgrade behavior are reproducible and testable. Automatic local upgrade is convenient but unsuitable for concurrent production replicas. Existing pre-Alembic databases must be backed up, checked against model metadata and stamped only when schemas match.

