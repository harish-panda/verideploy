#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
NAMESPACE="verideploy-local"

command -v kubectl >/dev/null || { echo "kubectl is required; install it before applying manifests." >&2; exit 1; }
kubectl apply -k "${ROOT_DIR}/deploy/kustomize/overlays/local"
kubectl rollout status deployment/verideploy-api --namespace "${NAMESPACE}" --timeout=120s
