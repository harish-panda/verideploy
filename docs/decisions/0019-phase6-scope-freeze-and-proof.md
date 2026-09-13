# ADR 0019 - Phase 6 Scope Freeze and Proof

**Status:** Accepted  
**Date:** 2026-09-13

## Context

The project has enough implemented breadth for its academic purpose. Adding more services
would increase presentation risk and make it harder to distinguish verified behavior from a
future architecture. The final report also needs one reproducible command and a direct path
from every important claim to evidence.

## Decision

Freeze feature development after Phase 5. Phase 6 may correct defects and documentation,
but it does not add product features.

Use `deploy/scripts/final-proof.sh` as the final engineering gate. It verifies API and portal
quality, manifest contracts, the live kind profile, Argo CD reconciliation, PostgreSQL RLS
and tracked credential hygiene. Retain the result with the exact tested commit.

Maintain the academic report in `docs/report/FINAL-REPORT-CONTENT.md` until the university
provides an editable template. Keep implementation claims separate from proposed extensions.
The narrated backup video and learner sign-offs remain student-owned evidence because they
must demonstrate Harish's understanding and identity.

## Consequences

- Reviewers receive a stable, reproducible system instead of a moving feature target.
- One proof command covers the main engineering claims while individual evidence records
  preserve detail.
- The Markdown report is complete as content but is not represented as an institution-formatted
  final submission.
- OIDC, OPA/Kyverno, distributed workers, a full observability stack, Terraform cloud profiles,
  physical tenant isolation and high availability remain explicitly deferred.
- A feature change after this decision requires a new risk assessment, tests, documentation
  and evidence rather than an informal edit before presentation.
