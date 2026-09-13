# Local cloud-native delivery

Phase 3 uses one resource-limited kind cluster and a Kustomize overlay. The API image
is loaded into kind locally, the Deployment uses a bounded RollingUpdate strategy, the
SQLite database is persisted in a 1 GiB PVC, and the Service exposes Prometheus-compatible
`/metrics` through scrape annotations. Argo CD consumes the same overlay from Git and
keeps pruning disabled for a safer semester demonstration.

## Bootstrap

Prerequisites: Docker Desktop, `kind`, `kubectl`, and `curl`.

```bash
./deploy/scripts/kind-up.sh
./deploy/scripts/kind-load.sh
./deploy/scripts/apply-local.sh
./deploy/scripts/verify-local.sh
```

The API is available through the kind NodePort at `http://127.0.0.1:30080` after the
cluster is ready. The verification script uses a temporary port-forward so it also
works when Docker Desktop does not route NodePorts to localhost.

## GitOps path

Install the pinned Argo CD non-HA presentation profile, then apply
`deploy/argocd/application.yaml`. Argo CD pulls `main`, renders
`deploy/kustomize/overlays/local`, and reports sync and health in its Application view.
The repository is private, so configure a repository-scoped read-only deploy key in
Argo CD. Never reuse a personal SSH key and never commit the deploy key.

```bash
./deploy/scripts/install-argocd.sh
kubectl apply -f deploy/argocd/application.yaml
kubectl -n argocd get application verideploy-local
```

Open the local UI without exposing it beyond the Mac:

```bash
kubectl -n argocd port-forward service/argocd-server 18081:443
```

Visit `https://127.0.0.1:18081`. The development certificate produces a local browser
warning. Retrieve the initial admin password only when needed and do not save it in the
repository or report:

```bash
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath='{.data.password}' | base64 --decode
```

## Delivery proof

- Approved release: the control-plane deployment endpoint emits a GitOps revision and a
  desired manifest pinned to the artifact digest; a local controller or Argo callback
  marks it synced.
- Runtime proof: readiness, rollout completion, observed image digest and telemetry
  checks are stored under the deployment and shown in the portal release detail.
- Recovery: change the overlay image, apply it, observe a new ReplicaSet, then run
  `./deploy/scripts/rollback-local.sh` and retain the rollout output.

## Resource profile

The cluster has one control-plane node. The Phase 4 application quota is 500m requested CPU,
1 GiB requested memory, 1.5 CPU limit, 2 GiB memory limit and twelve pods. Argo CD v3.5.2
is the pinned non-HA presentation profile. It can be removed or stopped outside rehearsals
because running every add-on continuously is unnecessary on an 18 GB laptop.

Phase 4 canary, blue-green, analysis and rollback procedures are in
`docs/operations/PROGRESSIVE-DELIVERY.md`.
