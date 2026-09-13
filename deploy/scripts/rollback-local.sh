#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="verideploy-local"
command -v kubectl >/dev/null || { echo "kubectl is required; install it before rollback." >&2; exit 1; }
kubectl rollout undo deployment/verideploy-api --namespace "${NAMESPACE}"
kubectl rollout status deployment/verideploy-api --namespace "${NAMESPACE}" --timeout=120s
