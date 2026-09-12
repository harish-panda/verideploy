# ADR 0005: OPA for Release Policy and Kyverno for Admission

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Use OPA/Rego for evidence-based release decisions and Kyverno for independent Kubernetes admission controls. Application code orchestrates and explains results but does not duplicate policy semantics.

## Consequences

The two gates demonstrate defense in depth and policy-as-code. They add learning and testing cost; only a small, versioned policy pack enters the MVP.

