#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUTPUT_FILE="$(mktemp)"
trap 'rm -f "${OUTPUT_FILE}"' EXIT

kubectl kustomize "${ROOT_DIR}/deploy/rollouts" >"${OUTPUT_FILE}"
grep -q 'kind: AnalysisTemplate' "${OUTPUT_FILE}"
grep -q 'kind: Rollout' "${OUTPUT_FILE}"
grep -q 'canary:' "${OUTPUT_FILE}"
grep -q 'blueGreen:' "${OUTPUT_FILE}"
grep -q 'rollbackWindow:' "${OUTPUT_FILE}"
grep -q 'prometheus:' "${OUTPUT_FILE}"
echo "Argo Rollouts manifest contract passed."

if kubectl get customresourcedefinition rollouts.argoproj.io >/dev/null 2>&1; then
  kubectl apply --dry-run=server -k "${ROOT_DIR}/deploy/rollouts" >/dev/null
  echo "Server-side Argo Rollouts validation passed."
else
  echo "Argo Rollouts CRDs are not installed; server validation was skipped."
fi
