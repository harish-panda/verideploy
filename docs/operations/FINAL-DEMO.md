# Final Demonstration Runbook

## Demonstration Goal

Show that VeriDeploy permits a release only when its identity, supply-chain evidence,
workload policy and runtime behavior meet explicit requirements. The demonstration uses
one safe case, one pre-deployment block and one runtime abort.

## Preflight

Run this at least 30 minutes before the review:

```bash
cd /Users/harish/SRM/projects/verideploy
./deploy/scripts/final-proof.sh
```

Confirm the following before recording or presenting:

- Docker Desktop is running.
- `kubectl config current-context` returns `kind-verideploy`.
- `verideploy-local` reports `Synced` and `Healthy` in Argo CD.
- The portal opens and both light and dark modes remain readable.
- The laptop is connected to power and notifications are disabled.
- The local database backup command succeeds.
- `./deploy/scripts/demo-three-workloads.sh` reports the API, agent and MCP server as ready.

## Eight Minute Presentation Flow

### 1 Problem and Purpose 45 seconds

Explain that fast deployment does not prove release safety. Evidence exists across
scanners, signatures, policy results and runtime systems. VeriDeploy creates one
traceable release case and stops unsafe promotion with named reasons.

### 2 Architecture 60 seconds

Show `docs/diagrams/DEPLOYMENT.md`. Explain the portal, FastAPI control plane,
PostgreSQL or local SQLite profile, evidence normalization, deterministic policy,
GitHub, Argo CD and Argo Rollouts. State that the browser never receives cluster
credentials.

### 3 Safe Release 90 seconds

Select **Run safe release**. Point out the commit SHA, immutable image digest, evidence
types and individual policy rules. Show the approved decision, GitOps deployment,
runtime verification and promoted canary.

Expected result:

```text
Decision: Approved
Canary: Candidate promoted
Traffic: 100 percent candidate
```

### 4 Unsafe Supply Chain Release 75 seconds

Select **Prove blocked release**. Show the critical vulnerability rule, exact count and
remediation. Emphasize that VeriDeploy never creates a deployment for a blocked release.

Expected result:

```text
Decision: Blocked
Reason: Critical vulnerabilities detected
Deployment: Not created
```

### 5 Runtime Failure 75 seconds

Select **Prove unsafe canary**. Explain that pre-release evidence can pass while runtime
behavior still fails. Show the error-rate or latency threshold, automatic abort and zero
candidate traffic.

Expected result:

```text
Rollout: Aborted
Candidate traffic: 0 percent
Stable digest: Preserved
```

### 6 Agent and MCP Workloads 60 seconds

Run the AI-agent and MCP release-profile examples. Then find **Live workload lab**, select
**Check services** and select **Run agent + MCP**. Show three ready processes, protocol
`2026-07-28`, tool discovery, the `assess_release_readiness` call and the four-step trace.
Explain that the default agent is deterministic and read-only; Ollama is optional.

### 7 Tenant and Audit Proof 45 seconds

Show rule results and audit history. Explain that API filters, parent checks, RBAC,
quotas and PostgreSQL row-level security prevent cross-tenant access. Do not claim
physical tenant isolation.

### 8 Result and Limitations 30 seconds

State the measured proof: 133 API tests, 96 percent statement coverage, two PostgreSQL
integration tests, six component tests and five live browser tests. Close with the
limits in `docs/LIMITATIONS.md`.

## Argo CD View

```bash
kubectl -n argocd port-forward service/argocd-server 18081:443
```

Open `https://127.0.0.1:18081`, sign in as `admin` and select `verideploy-local`.
Expected state: `Synced`, `Healthy`, operation `Succeeded`.

## Failure Recovery

If the portal cannot reach the kind NodePort, use the verification script's temporary
port-forward or run:

```bash
kubectl -n verideploy-local port-forward service/verideploy-api 18000:8000
```

If the API pod fails, inspect it before changing anything:

```bash
kubectl -n verideploy-local get pods
kubectl -n verideploy-local describe deployment verideploy-api
kubectl -n verideploy-local logs deployment/verideploy-api --tail=100
```

Restore SQLite data only from a verified backup and follow
`docs/operations/LOCAL-DATA-AND-BACKUP.md`.

## Backup Recording Plan

Record one continuous 8 to 10 minute video after the live rehearsal passes. Capture the
title slide, architecture, safe release, blocked release, aborted canary, agent profile,
MCP profile, Argo CD status and final results. Keep a second copy outside the repository.
Never record passwords, deploy keys, tokens, personal notifications or terminal history.

The recording remains a student-owned action because it requires Harish's narration and
identity. The runbook defines every required scene and expected result.
