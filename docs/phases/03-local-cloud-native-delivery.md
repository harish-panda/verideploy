# Phase 3 - Local Cloud-Native Delivery

## Goal

Connect approved decisions to a reproducible, resource-conscious Kubernetes environment.
The control plane creates a desired-state record only for a current approved release;
GitOps reconciles that desired state, and runtime checks prove that the observed digest,
readiness, rollout and telemetry match the intent.

## Deliverables

Resource-limited kind cluster, local image flow, Kustomize configuration, Argo CD
Application manifest, rolling deployment, persistent local data, Prometheus-compatible
telemetry and deployment evidence.

## Implemented contract

- `POST /api/v1/releases/{release_id}/deployments` rejects blocked, warning, stale or unevaluated releases.
- The response stores a deterministic `gitops_revision`, desired digest, namespace, rollout strategy and rendered manifest.
- `POST /api/v1/deployments/{deployment_id}/sync` represents a GitOps reconciliation callback and requires the release decision to remain current and approved.
- `POST /api/v1/deployments/{deployment_id}/verify` stores rollout, readiness, image-digest and telemetry checks; failures produce `degraded` state rather than being hidden.
- `GET /api/v1/deployments/{deployment_id}` and `/verifications`, plus release detail, expose tenant-scoped delivery state and proof.
- `/metrics` provides label-free Prometheus text for local scraping.

## Exit Criteria

Only approved releases enter delivery and the portal shows GitOps and runtime verification state.

## Proof

Only an approved release can create a deployment, and its runtime checks are visible in
the portal. The reproducible local proof is:

```bash
./deploy/scripts/kind-up.sh
./deploy/scripts/kind-load.sh
./deploy/scripts/apply-local.sh
./deploy/scripts/verify-local.sh
```

The proof includes cluster bootstrap, image loading, PVC binding, rollout output,
readiness, Prometheus metrics, the pinned Argo CD controller/UI and the rollback
procedure in `deploy/README.md`. The retained command transcript is
`docs/evidence/PHASE-3-KUBERNETES-PROOF.md`.
