# Phase 1 Verification

**Date:** 2026-09-12

## Demonstrated Outcome

A reviewer can create a local tenant, run a safe release and a deliberately unsafe release, inspect immutable artifact identity and evidence, see rule-level reasons and remediation, and verify tenant-scoped audit history.

## Automated Evidence

- Python: 64 passed, 1 optional PostgreSQL test skipped in the default local run, 96% statement coverage.
- PostgreSQL 17: the optional test passed against the disposable Compose profile, covering migrations, schema parity, the complete approved release flow and a cross-tenant denial.
- Portal: ESLint passed, 2 component tests passed, strict TypeScript production build passed.
- Browser: 5 Playwright Chrome tests passed, including desktop keyboard focus, mobile layout, light/dark persistence and contrast, 56-pixel onboarding fields, and a live API flow that produced both approved and blocked releases.
- Migration head: `0004_background_jobs`.

## Artifacts

- `openapi-phase1.json`: generated API contract.
- `screenshots/phase1-safe-live.png`: real approved release and evidence.
- `screenshots/phase1-blocked-live.png`: real blocked release, critical rule and remediation.
- `screenshots/phase1-bento-dark.png` and `screenshots/phase1-bento-light.png`: deterministic dashboard proof in both themes.
- `screenshots/phase1-onboarding-dark.png` and `screenshots/phase1-onboarding-light.png`: onboarding and platform-sized field proof in both themes.

## Boundaries

The local signed JWT adapter proves claim validation and RBAC behavior but is not a production identity provider. FastAPI background tasks prove the durable job boundary locally; Redis dispatch is Phase 2. SQLite is the presentation database, while PostgreSQL compatibility is independently tested. External scanners, Kubernetes and GitOps begin after the Phase 1 gate.
