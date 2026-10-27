# Setup and Cleanup

## Purpose

This runbook prepares a repeatable local presentation while protecting the persistent
database and preventing commands from targeting an unrelated Kubernetes cluster.

## Prerequisites

- macOS with Docker Desktop running
- Python 3.12 virtual environment already created at `.venv`
- Node `v22.23.4` and dependencies installed under `apps/portal/node_modules`
- `kind` and `kubectl`
- At least 18 GB system RAM and approximately 20 GB free disk for a comfortable demo

`apps/portal/.nvmrc` is the single place the Node version is pinned. CI installs it through
`node-version-file`, and locally `nvm use` in `apps/portal` selects the same one:

```bash
cd apps/portal && nvm install && nvm use   # installs v22.23.4 if it is missing
```

`deploy/scripts/final-proof.sh` and `deploy/scripts/e2e-stack.sh` need `npm`. nvm activates
Node only for interactive shells, so both scripts source `deploy/scripts/lib/node-env.sh`
first, which puts the pinned Node on `PATH` when it is missing — falling back to nvm's
`default` alias if that exact version is not installed. A run started non-interactively — an
editor task, a hook, cron, or another script — therefore works without editing any shell
startup file. The helper is a no-op when `npm` already resolves, so an interactive run keeps
the version you selected.

## Start Docker Compose Profile

Start only the control API and portal:

```bash
cd /Users/harish/SRM/projects/verideploy
docker compose up -d postgres api portal
docker compose ps
```

Start the complete three-workload demonstration, including the release-advisor agent and
release-safety MCP server:

```bash
./deploy/scripts/demo-three-workloads.sh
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
./deploy/scripts/apply-demo-workloads.sh
```

Before applying anything, confirm:

```bash
kubectl config current-context
```

The expected value is `kind-verideploy`.

## Verify

```bash
./deploy/scripts/final-proof.sh
./deploy/scripts/verify-demo-workloads.sh
```

The script fails if the Kubernetes context differs, any test fails, the PVC or API is
unhealthy, Argo CD is not `Synced` and `Healthy`, PostgreSQL RLS proof fails, or a tracked
credential pattern is detected.

## Access Services

Portal through Docker Compose:

```text
http://127.0.0.1:3000
```

Control API OpenAPI through Docker Compose:

```text
http://127.0.0.1:8000/docs
```

Release-advisor agent OpenAPI through Docker Compose:

```text
http://127.0.0.1:8001/docs
```

Release-safety MCP Streamable HTTP endpoint through Docker Compose:

```text
http://127.0.0.1:8002/mcp
```

The MCP URL is a protocol endpoint for MCP clients, not a browser page. Use the portal's
**Run agent + MCP** action or `./deploy/scripts/demo-three-workloads.sh` to demonstrate it.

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

To stop only the optional agent and MCP workloads while retaining their images and all
database data:

```bash
docker compose stop agent mcp-server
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
