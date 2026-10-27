# Phase 6 Final Verification

**Date:** 2026-09-13  
**Initial implementation proof:** `84ae14b353064f574c79fb56e6647cce83b85449`

**Frozen Phase 6 pack rerun:** `0a5cf706b1597d62607b3fe1c46bf44e331344e7`

**Kubernetes context:** `kind-verideploy`  
**Command:** `./deploy/scripts/final-proof.sh`

**Latest run:** 2026-10-27, on commit `c8a8f2e64e9d9a0b489d2ebbca65db1665876716`; see
[Proof Run (2026-10-27)](#proof-run-2026-10-27). The run before it, covering the post-freeze
roadmap and its follow-ups, is [Post-Freeze Roadmap
Proof](#post-freeze-roadmap-proof-2026-10-02). The sections below it record the Phase 6
baseline.

> **Commit identifiers recorded before the 2026-10-27 history reauthoring no longer resolve.**
> Every commit in this repository was rebuilt that day under one author identity, which
> changed every commit hash. Those hashes are the ones that existed when each proof ran, and
> they are deliberately left unchanged so the record stays faithful to what was tested. To
> resolve one against the current history, translate it through
> [Commit identifier mapping](#commit-identifier-mapping-2026-10-27-reauthoring) at the end
> of this file. The identifier in [Proof Run (2026-10-27)](#proof-run-2026-10-27) is from the
> reauthored history and needs no translation.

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

## Post-Freeze Roadmap Proof (2026-10-02)

The seven-gate proof passed against the build that contains roadmap phases A, B, C, E and F,
service monitoring, and the follow-ups:
- delivery controls (ADR 0031)
- platform checks and the added frameworks (ADR 0032)
- two-step sign-in (ADR 0033)

**Tested code:** the working tree on top of commit `4dbfce327b2f083e52d6d3e333ed0dee6edef461`,
including the uncommitted follow-ups listed above. Record the commit that captures this tree
here once it is made.

**Image:** `verideploy-api:local`, rebuilt from that tree with `./deploy/scripts/kind-load.sh`.
On start-up it migrated the cluster's SQLite data claim from `0007_progressive_rollouts` to
`0014_two_step_sign_in`.

### How the cluster was brought to the new build

- The kind node had been stopped for two weeks. It was restarted with
  `docker start verideploy-control-plane`, and every pod recovered.
- A rolling restart of the API could not start a surge pod, because the namespace quota
  (`limits.cpu` 1350m of 1500m) is the intended laptop profile. The restart was undone, which
  also left the Git-declared template unchanged for Argo CD. The API pod was then replaced in
  place, and with the same image tag it started the new image.
- The agent and MCP Deployments restarted normally.

### Gate results

1. **API:**
   - Ruff lint passed; format check passed for 188 files.
   - Pytest: 272 passed, 6 skipped.
   - Coverage: 96 percent of 5,109 statements.
2. **Portal:**
   - ESLint passed.
   - Vitest: 71 tests in 16 files passed.
   - Production build passed, with a 404 KB main bundle and rarely used pages loaded on demand.
3. **Manifests:**
   - The local overlay rendered with the API, data claim, agent and MCP.
   - The Argo Rollouts contract and server-side validation passed.
4. **Live cluster:**
   - The API, agent and MCP Deployments were each `1/1`.
   - The data claim was `Bound`.
   - Readiness passed. Metrics showed 5 releases, 5 decisions, 3 deployments (2 healthy) and
     3 rollouts (2 promoted, 1 aborted).
   - The agent answered through MCP `2026-07-28`, with ACCEPT for a healthy promoted release
     and BLOCK for an MCP server with token passthrough.
5. **Argo CD:** `verideploy-local` was `Synced` and `Healthy` at revision
   `b5b76d42d41212000b49f0a14331107071d206b8`.
   - That is the newest commit on the GitHub remote. The local overlay it renders is unchanged
     by the later, unpushed commits, which changed only the HA overlay, the Helm chart and
     application code.
   - Push them so the reconciled revision matches.
6. **PostgreSQL:** migration parity and non-owner RLS isolation passed (6 passed) on
   PostgreSQL 17 with migration 0014.
7. **Hygiene:** `git diff --check` and the credential scan passed.
   - The first attempt failed this gate on two trailing blank lines in new files. They were
     fixed, and the whole proof was run again.

### Live browser runs against the cluster

The portal ran with `VERIDEPLOY_API_TARGET=http://127.0.0.1:30080`. Only port 30080 is mapped
from the kind node, so the agent was reached through a temporary
`kubectl port-forward svc/verideploy-release-advisor-agent 18001:8001`, closed afterwards.

**17 Playwright tests passed:**
- **`live-flow` (1):**
  - promoted canary
  - aborted canary
  - blocked release
  - AI agent and MCP server releases
  - runtime lab with all three services ready and an agent answer
- **`portal` (4):** keyboard navigation, themes and contrast, mobile layout, onboarding.
- **`admin-capabilities` (12):**
  - members and roles
  - teams
  - every release type
  - legal hold and evidence bundle
  - teammate approval, never self-approval
  - monitoring and alerts
  - audit and compliance exports
  - organization policy and password
  - service registration
  - deploy and canary start
  - pause, resume, abort and rollback
  - two-step sign-in with real TOTP codes and an organization-wide requirement

The retained screenshots in `screenshots/` were regenerated by this run. The specs decline the
first-visit tour offer, so it does not cover the evidence.

## Proof Run (2026-10-27)

The seven-gate proof was run again after the Node version pin and the history reauthoring, to
replace the commit identifier that the rewrite invalidated.

**Tested commit:** `c8a8f2e64e9d9a0b489d2ebbca65db1665876716`, a clean tree with no
uncommitted changes. This is the first entry in this file whose identifier belongs to the
reauthored history, so it needs no translation through the mapping below.

**Command:** `./deploy/scripts/final-proof.sh`, run from a non-interactive shell in which
`npm` was not on `PATH`. The script resolved Node `v22.23.4` itself through
`deploy/scripts/lib/node-env.sh`, which is what that helper exists to prove.

### Gate results

1. **API:** Ruff lint passed; the format check passed for 188 files. Pytest: 272 passed,
   6 skipped, in 69 seconds. Coverage: 96 percent of 5,109 statements.
2. **Portal:** ESLint passed. Vitest: 71 tests across 16 files passed. The TypeScript project
   build and the Vite production build passed.
3. **Manifests:** the local overlay rendered with the API, data claim, agent and MCP. The
   Argo Rollouts contract checks and Kubernetes server-side validation passed.
4. **Live cluster:** `verideploy-api`, `verideploy-release-advisor-agent` and
   `verideploy-release-safety-mcp` were each `1/1`. The `verideploy-data` claim was `Bound`
   at 1 GiB. Readiness passed. The metrics endpoint reported 38 releases, 38 decisions,
   31 deployments (25 healthy) and 31 rollouts (19 promoted, 6 aborted). The agent answered
   over MCP `2026-07-28` with `ACCEPT` for an approved release on a healthy promoted
   deployment, and `BLOCK` for the unsafe case.
5. **Argo CD:** `verideploy-local` was `Synced` and `Healthy` at revision
   `c8a8f2e64e9d9a0b489d2ebbca65db1665876716` — the same commit that was tested, so the
   cluster was reconciling exactly this tree.
6. **PostgreSQL:** 6 integration tests passed against the disposable PostgreSQL 17 profile,
   covering migration parity, non-owner RLS isolation and RLS coverage of every tenant-owned
   table. The proof script stopped the disposable service afterwards.
7. **Hygiene:** `git diff --check` and the tracked-credential scan passed.

The live browser specs were not re-run, so the retained screenshots and the browser results
in the 2026-10-02 section above still describe that run.

## Commit identifier mapping (2026-10-27 reauthoring)

On 2026-10-27 every commit in this repository was rebuilt so that all 37 commits carry one
author and committer identity, `Harish Panda
<88456023+harish-panda@users.noreply.github.com>`, instead of a mixture of two identities.
Rebuilding a commit changes its hash, so every identifier recorded earlier in this file now
names a commit that is no longer reachable.

Nothing about the tested software changed. Each commit kept its tree, its message bytes, its
author date and its commit date; only the identity fields differ. That was verified pair by
pair for all 37 commits, and the new head's tree hash
(`8d2aa0e0d560e007fe01703d53c0f3bfbf6029e0`) is identical to the tree that passed the
seven-gate proof before the rewrite. The proof results recorded above therefore still
describe the current code.

The hashes above are left as they were so this file continues to say what was actually
tested at the time. Use this table to translate them:

| Recorded above | Current history | Commit subject |
| --- | --- | --- |
| `84ae14b35306` | `a826be450036` | docs: record argocd sync proof |
| `0a5cf706b159` | `f6b2cea799d3` | docs: complete phase6 final proof pack |
| `f9b7de046d0c` | `668e94f5eb11` | ops: retain phase3 argocd proof |
| `fa69a18bbe2f` | `552b3fba8375` | feat: run agent and mcp demo workloads |
| `4dbfce327b2f` | `8fd7068e7fc5` | feat: complete enterprise roadmap for multi-team release governance |
| `b5b76d42d412` | `f074e3ca7848` | docs: update project status and add requested report sections |

The same identifiers are cited in `docs/STATUS.md`, `docs/evidence/EVIDENCE-INDEX.md`,
`docs/evidence/THREE-WORKLOAD-PROOF.md`, `docs/evidence/PHASE-3-KUBERNETES-PROOF.md` and
`docs/report/FINAL-REPORT-CONTENT.md`; this table is the single place they are resolved.

The complete 37-entry mapping is committed alongside this file as
`COMMIT-REAUTHOR-MAP-2026-10-27.txt`, one commit per line as old hash, new hash and subject,
oldest first. To resolve an identifier that is not in the table above:

```bash
grep -i '^<old-hash>' docs/evidence/COMMIT-REAUTHOR-MAP-2026-10-27.txt
```
