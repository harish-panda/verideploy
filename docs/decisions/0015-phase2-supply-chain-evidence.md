# ADR 0015: Normalize and bind supply-chain evidence at ingestion

## Status

Accepted

## Context

Phase 1 used compact synthetic evidence payloads. A production-oriented release gate
must distinguish a report produced by a named tool from an arbitrary claim, and it must
prevent a valid report for one image from being reused for another image.

## Decision

Phase 2 exposes one report endpoint per producer family. Each endpoint validates the
producer-specific schema, records tool and schema versions, computes a canonical SHA-256
content hash over the subject digest and report, and rejects a subject digest that does
not equal the release artifact digest. The normalized payload stores only safe summaries
plus the raw SBOM, Trivy and provenance reports; Gitleaks findings are redacted before
storage. Evidence is marked `integrity_verified` only when it came through a verified
report endpoint. The policy requires all five evidence kinds and checks their binding.

CI keeps scanner generation separate from policy evaluation: the default workflow is
read-only and proves the contract; local producer commands generate presentation reports.
Cosign signing uses an ephemeral local key, and GitHub artifact attestations remain an
optional public-repository integration because repository plan and visibility affect
availability and metadata retention.

## Consequences

- Operators receive stable rule IDs, sources, versions, hashes and remediation text.
- A tenant cannot attach another tenant's release evidence because all queries remain tenant scoped.
- Raw scanner JSON can be inspected for SBOM, vulnerability and provenance debugging,
  while secret values are intentionally not retained.
- The default proof works without a registry or external report storage, but production
  registry signing and long-lived identity trust roots remain later hardening work.
- Adding a new scanner requires a normalizer, endpoint schema, policy mapping, tests and
  documentation instead of silently accepting arbitrary JSON.

## Verification

See `apps/api/tests/test_supply_chain_sbom.py`,
`apps/api/tests/test_supply_chain_reports.py`, migration revision
`0005_supply_chain_evidence`, and the `supply-chain-contract` job in `.github/workflows/ci.yml`.
