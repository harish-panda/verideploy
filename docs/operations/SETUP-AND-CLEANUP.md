# Setup and Cleanup

## Purpose

This runbook prepares a repeatable local presentation while protecting the persistent
database and preventing commands from targeting an unrelated Kubernetes cluster.

## Prerequisites

- macOS with Docker Desktop running
- Python 3.12 virtual environment already created at `.venv`
- Node dependencies installed under `apps/portal/node_modules`
- `kind` and `kubectl`
- At least 18 GB system RAM and approximately 20 GB free disk for a comfortable demo

## Start Docker Compose Profile

```bash
cd /Users/harish/SRM/projects/verideploy
docker compose up -d postgres api portal
docker compose ps
```

The persistent PostgreSQL volume is `postgres-data`. Stopping containers does not delete
the volume.

## Start Kubernetes Profile

```bash
./deploy/scripts/kind-up.sh
./deploy/scripts/kind-load.sh
./deploy/scripts/apply-local.sh
./deploy/scripts/install-argo-rollouts.sh
kubectl apply -k deploy/rollouts
./deploy/scripts/install-argocd.sh
kubectl apply -f deploy/argocd/application.yaml
```

Before applying anything, confirm:

```bash
kubectl config current-context
```

The expected value is `kind-verideploy`.

## Verify

```bash
./deploy/scripts/final-proof.sh
```

The script fails if the Kubernetes context differs, any test fails, the PVC or API is
unhealthy, Argo CD is not `Synced` and `Healthy`, PostgreSQL RLS proof fails, or a tracked
credential pattern is detected.

## Access Services

Portal through Docker Compose:

```text
http://127.0.0.1:3000
```

API through kind NodePort:

```text
http://127.0.0.1:30080
```

Argo CD UI:

```bash
kubectl -n argocd port-forward service/argocd-server 18081:443
```

Open `https://127.0.0.1:18081` and stop the port-forward with `Control+C`.

## Back Up Data

Follow `docs/operations/LOCAL-DATA-AND-BACKUP.md`. Create and test a backup before a
demonstration. Do not treat a Kubernetes PVC or Docker volume as a backup.

## Safe Stop

Stop Compose containers while retaining PostgreSQL data:

```bash
docker compose stop
```

Stop temporary port-forwards with `Control+C`.

The kind cluster can remain stopped through Docker Desktop when it will be reused soon.

## Destructive Cleanup

The following actions remove local environments and require a verified backup first.
Run them manually only when the target names are correct:

```bash
kind delete cluster --name verideploy
docker compose down --volumes
```

The first command removes the kind cluster and its PVC. The second removes the Compose
PostgreSQL volume. Neither action can be recovered without a separate backup.
