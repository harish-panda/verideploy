#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXPECTED_CONTEXT="kind-verideploy"

# nvm only activates Node for interactive shells, so find it before the gate below.
. "$(dirname "${BASH_SOURCE[0]}")/lib/node-env.sh"

for command_name in kubectl docker npm; do
  command -v "${command_name}" >/dev/null || {
    echo "${command_name} is required for the final proof." >&2
    exit 1
  }
done

if [[ "$(kubectl config current-context)" != "${EXPECTED_CONTEXT}" ]]; then
  echo "Refusing to operate on an unexpected Kubernetes context." >&2
  echo "Expected: ${EXPECTED_CONTEXT}" >&2
  echo "Current:  $(kubectl config current-context)" >&2
  exit 1
fi

cd "${ROOT_DIR}"

echo "[1/7] API lint, format and tests"
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest --cov=verideploy --cov-report=term-missing

echo "[2/7] Portal lint, component tests and production build"
(
  cd apps/portal
  npm run lint
  npm run test
  npm run build
)

echo "[3/7] Kubernetes manifest contracts"
kubectl kustomize deploy/kustomize/overlays/local >/tmp/verideploy-final-local.yaml
grep -q 'kind: Deployment' /tmp/verideploy-final-local.yaml
grep -q 'image: verideploy-api:local' /tmp/verideploy-final-local.yaml
grep -q 'kind: PersistentVolumeClaim' /tmp/verideploy-final-local.yaml
grep -q 'name: verideploy-release-advisor-agent' /tmp/verideploy-final-local.yaml
grep -q 'name: verideploy-release-safety-mcp' /tmp/verideploy-final-local.yaml
./deploy/scripts/verify-rollouts.sh

echo "[4/7] Live rollout, PVC, readiness and metrics"
./deploy/scripts/verify-local.sh
./deploy/scripts/verify-demo-workloads.sh

echo "[5/7] Argo CD source reconciliation"
test "$(kubectl -n argocd get application verideploy-local -o jsonpath='{.status.sync.status}')" = "Synced"
test "$(kubectl -n argocd get application verideploy-local -o jsonpath='{.status.health.status}')" = "Healthy"
kubectl -n argocd get application verideploy-local -o wide

echo "[6/7] PostgreSQL migration and RLS integration"
docker compose --profile integration up --detach --wait postgres-test
cleanup_postgres_test() {
  docker compose --profile integration stop postgres-test >/dev/null
}
trap cleanup_postgres_test EXIT
VERIDEPLOY_TEST_POSTGRES_URL='postgresql+psycopg://verideploy:verideploy@127.0.0.1:5433/verideploy_test' \
  .venv/bin/pytest apps/api/tests/test_postgres_integration.py -q
cleanup_postgres_test
trap - EXIT

echo "[7/7] Repository hygiene"
git diff --check
if git grep -n -E 'BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]+'; then
  echo "A tracked credential-like pattern requires review." >&2
  exit 1
fi

echo "Final proof passed. Retain this output with the tested commit identifier."
git rev-parse HEAD
