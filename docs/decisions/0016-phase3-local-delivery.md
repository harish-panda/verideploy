# ADR 0016: Resource-conscious local GitOps delivery

## Status

Accepted

## Context

Phase 3 needs a real cloud-native delivery boundary without requiring a paid cluster
or risking Harish's 18 GB Mac. The demo must prove that an approved release becomes
an immutable workload, that Kubernetes reached the intended state, and that runtime
health is checked separately from reconciliation.

## Decision

Use one control-plane kind cluster with explicit CPU, memory and pod quotas. Build the
API image locally, load it into kind, and deploy a Kustomize local overlay. The overlay
uses a file-backed SQLite PVC, a non-root API Deployment with bounded RollingUpdate,
readiness/liveness probes, resource requests/limits and a NodePort Service. Keep the
Argo CD Application manifest in Git with automated sync and self-heal enabled but
pruning disabled for presentation safety.

The API is the release-safety boundary: it will create a deployment only for a current
approved decision. It stores a deterministic GitOps revision and a digest-pinned
manifest, accepts a sync callback, and persists named runtime verification checks.
Prometheus-compatible metrics remain label-free in the local MVP to avoid accidental
tenant or secret exposure.

## Consequences

- The entire delivery proof runs locally and is reproducible without a registry,
  cloud account or paid observability service.
- The PVC preserves the presentation database across pod restarts and image rebuilds.
- The bounded rollout and probes make failure visible, while `rollout undo` provides a
  simple recovery demonstration.
- Argo CD v3.5.2 is installed as a pinned non-HA presentation profile. It remains an
  on-demand add-on because kind resource usage is constrained.
- The private GitHub source uses a repository-scoped read-only deploy key. Personal SSH
  credentials are not copied into the cluster.
- Production concerns such as multi-node scheduling, external secret stores, signed
  Git commits and tenant-aware metrics remain Phase 4-6 hardening work.

## Verification

See `deploy/README.md`, `deploy/scripts/install-argocd.sh`,
`deploy/scripts/verify-local.sh`, `apps/api/tests/test_deployments.py`, and evidence
entries E-0301 through E-0305.
