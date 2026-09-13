# Phase 3 Kubernetes and Argo CD Proof

**Captured:** 2026-09-13 19:34 IST

**Cluster context:** `kind-verideploy`

**Purpose:** Final-report evidence for local GitOps delivery, persistence, readiness and observability.

## Argo CD Installation

The pinned non-HA Argo CD v3.5.2 installation completed with all presentation
components ready:

```text
deployment.apps/argocd-applicationset-controller   1/1
deployment.apps/argocd-dex-server                  1/1
deployment.apps/argocd-notifications-controller    1/1
deployment.apps/argocd-redis                       1/1
deployment.apps/argocd-repo-server                 1/1
deployment.apps/argocd-server                      1/1
statefulset.apps/argocd-application-controller     1/1
image=quay.io/argoproj/argocd:v3.5.2
```

The UI service was reached through a localhost-only port-forward:

```text
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

ok
```

## GitOps Reconciliation

The private GitHub repository authorizes only the generated repository-scoped read-only
deploy key. Argo CD pulled `main`, rendered the local Kustomize overlay and reconciled it:

```text
application=verideploy-local
revision=f9b7de046d0cc2f6ea71ed7d8cbffcd38caf0132
sync=Synced
health=Healthy
operation=Succeeded
message=successfully synced (all tasks run)
```

This separates delivery duties: GitHub stores desired state, Argo CD has read-only source
access, and the in-cluster controller performs reconciliation. No personal SSH key or
cluster credential is stored in the repository.

## Deployment Rollout

```text
deployment "verideploy-api" successfully rolled out
NAME                             READY   UP-TO-DATE   AVAILABLE
deployment.apps/verideploy-api   1/1     1            1
desired=1 ready=1 updated=1
```

## Persistent Volume Claim

```text
NAME                                    STATUS   CAPACITY   ACCESS MODES   STORAGECLASS
persistentvolumeclaim/verideploy-data   Bound    1Gi        RWO            standard
```

`Bound` proves that Kubernetes provisioned storage for the SQLite presentation database.
The PVC survives API pod replacement; it is not a substitute for the separate backup
procedure.

## Readiness

`deploy/scripts/verify-local.sh` port-forwarded the API service and received a successful
response from `/health/ready` before reading metrics. The Kubernetes Deployment also
reported one desired, ready and updated replica.

## Prometheus-Compatible Metrics

```text
verideploy_releases_total 5
verideploy_decisions_total 5
verideploy_deployments_total 3
verideploy_deployments_healthy 2
verideploy_rollouts_total 3
verideploy_rollouts_promoted 2
verideploy_rollouts_aborted 1
```

The metrics omit tenant IDs, artifact identifiers and other high-cardinality or sensitive
labels. They prove that the control plane exposes operational outcomes without leaking
tenant context.

## Reproduce

```bash
./deploy/scripts/install-argocd.sh
./deploy/scripts/verify-local.sh
kubectl -n argocd port-forward service/argocd-server 18081:443
```

The Argo CD Application should report `Synced` and `Healthy` before a presentation. A
different revision, repository authentication error or degraded health must be investigated
instead of being hidden or manually relabeled.
