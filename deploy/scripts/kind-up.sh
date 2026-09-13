#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="${VERIDEPLOY_KIND_CLUSTER:-verideploy}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

command -v kind >/dev/null || { echo "kind is required; install it before bootstrapping." >&2; exit 1; }
command -v kubectl >/dev/null || { echo "kubectl is required; install it before bootstrapping." >&2; exit 1; }

if ! kind get clusters | grep -Fxq "${CLUSTER_NAME}"; then
  kind create cluster --config "${ROOT_DIR}/deploy/kind/cluster.yaml"
fi

kubectl cluster-info --context "kind-${CLUSTER_NAME}"
