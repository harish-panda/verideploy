#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXPECTED_CONTEXT="kind-verideploy"
NAMESPACE="verideploy-local"

command -v kubectl >/dev/null || {
  echo "kubectl is required to apply the demo workloads." >&2
  exit 1
}

if [[ "$(kubectl config current-context)" != "${EXPECTED_CONTEXT}" ]]; then
  echo "Refusing to operate on an unexpected Kubernetes context." >&2
  echo "Expected: ${EXPECTED_CONTEXT}" >&2
  echo "Current:  $(kubectl config current-context)" >&2
  exit 1
fi

kubectl apply -k "${ROOT_DIR}/deploy/kustomize/overlays/local"
kubectl rollout status deployment/verideploy-release-safety-mcp \
  --namespace "${NAMESPACE}" --timeout=120s
kubectl rollout status deployment/verideploy-release-advisor-agent \
  --namespace "${NAMESPACE}" --timeout=120s
kubectl get deployment/verideploy-api \
  deployment/verideploy-release-safety-mcp \
  deployment/verideploy-release-advisor-agent \
  service/verideploy-api \
  service/verideploy-release-safety-mcp \
  service/verideploy-release-advisor-agent \
  --namespace "${NAMESPACE}"
