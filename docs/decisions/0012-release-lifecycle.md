# ADR 0012: Evidence-Versioned Release Decisions

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Model release progress as explicit transitions. A pending release may enter evaluation, and evaluation may end as approved, warning or blocked. Changing evidence after a decision increments the release evidence revision and moves the release back to `evidence_pending`.

Store the evaluated evidence revision on every decision. Repeating evaluation without changing evidence returns the existing decision rather than creating a duplicate.

## Consequences

Reviewers can distinguish a current decision from historical decisions, and transient client retries do not produce contradictory duplicate records. Database locking and request idempotency keys are still required for concurrent create requests and will be implemented separately.
