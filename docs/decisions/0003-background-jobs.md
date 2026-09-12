# ADR 0003: Redis-Backed Background Jobs

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Use Redis-backed Python workers for scans, evidence normalization and integration polling. Select the smallest maintained library during Phase 1 dependency validation; domain code depends on an internal job interface.

## Consequences

Long operations do not block API requests and retries are controllable. Redis adds one local service; the adapter prevents a library choice from entering domain logic.

