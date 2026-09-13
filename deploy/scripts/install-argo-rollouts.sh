#!/usr/bin/env bash
set -euo pipefail

VERSION="${VERIDEPLOY_ARGO_ROLLOUTS_VERSION:-v1.10.0}"
NAMESPACE="argo-rollouts"
MANIFEST="https://github.com/argoproj/argo-rollouts/releases/download/${VERSION}/install.yaml"

command -v kubectl >/dev/null || { echo "kubectl is required." >&2; exit 1; }
kubectl create namespace "${NAMESPACE}" --dry-run=client -o yaml | kubectl apply -f -
# The Rollout and AnalysisRun CRDs exceed the client-side apply annotation limit.
kubectl apply --server-side --namespace "${NAMESPACE}" --filename "${MANIFEST}"
kubectl rollout status deployment/argo-rollouts --namespace "${NAMESPACE}" --timeout=180s
