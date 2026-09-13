# Phase 6 Final Verification

**Date:** 2026-09-13  
**Initial implementation proof:** `84ae14b353064f574c79fb56e6647cce83b85449`

**Frozen Phase 6 pack rerun:** `0a5cf706b1597d62607b3fe1c46bf44e331344e7`

**Kubernetes context:** `kind-verideploy`  
**Command:** `./deploy/scripts/final-proof.sh`

## Result

The seven-gate final proof completed successfully. The command fails before touching a
cluster unless the active context is exactly `kind-verideploy`.

## Gate Results

### 1. API quality and tests

- Ruff lint passed.
- Ruff format check passed for 125 files in the frozen Phase 6 pack rerun.
- Pytest result: 123 passed, 2 skipped, 12 warnings.
- Statement coverage: 96 percent across 1,812 statements.

The skipped cases are optional PostgreSQL cases in the default lightweight profile. The
dedicated PostgreSQL gate below ran the integration tests against PostgreSQL 17.

### 2. Portal quality and build

- ESLint passed.
- Vitest result: 5 tests across 4 files passed.
- Vite production build passed.
- A separate live Playwright run passed 5 Chromium scenarios against the real control plane:
  blocked release, keyboard navigation, theme persistence, mobile usability, onboarding
  sizing, safe promotion, unsafe abort and pre-deployment block.

### 3. Kubernetes manifest contracts

- The local Kustomize overlay rendered successfully.
- The rendered output contained the API Deployment, local image and persistent volume claim.
- Rolling, canary and blue-green Argo Rollouts examples passed their contract checks.
- Kubernetes server-side validation passed.

### 4. Live local Kubernetes state

- API Deployment: `1/1` ready.
- Data claim: `Bound`, 1 GiB.
- Readiness endpoint returned success.
- Metrics endpoint returned:
  - releases: 5
  - decisions: 5
  - deployments: 3
  - healthy deployments: 2
  - rollouts: 3
  - promoted rollouts: 2
  - aborted rollouts: 1

These values describe the retained local demonstration data. They are not production or
performance benchmarks.

### 5. Argo CD reconciliation

- Application: `verideploy-local`.
- Sync status: `Synced`.
- Health status: `Healthy`.
- Reconciled Git revision: `f9b7de046d0cc2f6ea71ed7d8cbffcd38caf0132`.

### 6. PostgreSQL migration and tenant isolation

- A disposable PostgreSQL integration profile started and became healthy.
- Migration-parity and non-owner RLS isolation tests passed: 2 passed.
- The disposable service was stopped by the proof script after the gate.

### 7. Repository hygiene

- `git diff --check` passed.
- The tracked-file scan found no private-key, classic GitHub token or fine-grained GitHub
  token pattern.

## Reproduction

Run from the repository root while Docker Desktop is active and the current Kubernetes
context is `kind-verideploy`:

```bash
./deploy/scripts/final-proof.sh
```

The script performs read-only verification except for starting and then stopping the
disposable `postgres-test` integration service. It does not delete the persistent demo
database, Kubernetes data claim or Git history.

## Claim Boundary

This result proves the checked local profiles and test scenarios. It does not prove public
cloud availability, high availability, compliance certification, penetration-test coverage,
physical tenant isolation or arbitrary AI-agent execution.

## Post-Freeze Three-Workload Extension

On 2026-09-14, the explicitly requested runnable agent and MCP extension passed the expanded
proof: 133 API tests, 2 skipped, 96 percent coverage across 1,972 statements, 6 portal tests,
5 live browser scenarios and three Kubernetes workload Deployments at `1/1`. The agent
negotiated MCP `2026-07-28` and proved both safe and blocked read-only tool calls. See
`THREE-WORKLOAD-PROOF.md` for the exact runtime boundary. The expanded proof was rerun
successfully against implementation commit `fa69a18bbe2f73298839738bef9ff1da23e4f0ae`.
