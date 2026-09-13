#!/usr/bin/env bash
set -euo pipefail

CLUSTER_NAME="${VERIDEPLOY_KIND_CLUSTER:-verideploy}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
IMAGE="${VERIDEPLOY_IMAGE:-verideploy-api:local}"

command -v docker >/dev/null || { echo "docker is required; install Docker Desktop." >&2; exit 1; }
command -v kind >/dev/null || { echo "kind is required; install it before loading images." >&2; exit 1; }

docker build --tag "${IMAGE}" "${ROOT_DIR}"
kind load docker-image "${IMAGE}" --name "${CLUSTER_NAME}"
