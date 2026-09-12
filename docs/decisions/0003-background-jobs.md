# ADR 0003: Redis-Backed Background Jobs

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Use Redis-backed Python workers for scans, evidence normalization and integration polling. Select the smallest maintained library during Phase 1 dependency validation; domain code depends on an internal job interface.

## Consequences

Long operations do not block API requests and retries are controllable. Redis adds one local service; the adapter prevents a library choice from entering domain logic.

## Phase 1 Implementation

Jobs are authoritative database records with queued, running, succeeded and failed states. FastAPI background tasks provide the zero-service local dispatcher, while `run_evaluation_job` is the queue-independent runner. Failures retain a stable code without raw exception text. A Redis-backed dispatcher is deferred until scanner integrations need cross-process durability in Phase 2.
