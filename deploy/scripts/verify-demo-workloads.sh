#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXPECTED_CONTEXT="kind-verideploy"
NAMESPACE="verideploy-local"

for command_name in kubectl curl; do
  command -v "${command_name}" >/dev/null || {
    echo "${command_name} is required to verify the demo workloads." >&2
    exit 1
  }
done

if [[ "$(kubectl config current-context)" != "${EXPECTED_CONTEXT}" ]]; then
  echo "Refusing to operate on an unexpected Kubernetes context." >&2
  echo "Expected: ${EXPECTED_CONTEXT}" >&2
  echo "Current:  $(kubectl config current-context)" >&2
  exit 1
fi

kubectl --namespace "${NAMESPACE}" port-forward service/verideploy-api 18000:8000 \
  >/tmp/verideploy-api-port-forward.log 2>&1 &
api_forward_pid=$!
kubectl --namespace "${NAMESPACE}" port-forward \
  service/verideploy-release-advisor-agent 18001:8001 \
  >/tmp/verideploy-agent-port-forward.log 2>&1 &
agent_forward_pid=$!
kubectl --namespace "${NAMESPACE}" port-forward \
  service/verideploy-release-safety-mcp 18002:8002 \
  >/tmp/verideploy-mcp-port-forward.log 2>&1 &
mcp_forward_pid=$!

cleanup() {
  kill "${api_forward_pid}" "${agent_forward_pid}" "${mcp_forward_pid}" 2>/dev/null || true
}
trap cleanup EXIT

for attempt in {1..20}; do
  if curl --fail --silent http://127.0.0.1:18000/health/ready >/dev/null \
    && curl --fail --silent http://127.0.0.1:18001/health/ready >/dev/null \
    && curl --fail --silent http://127.0.0.1:18002/health/ready >/dev/null; then
    break
  fi
  if [[ "${attempt}" == "20" ]]; then
    echo "The Kubernetes workload port-forwards did not become ready." >&2
    exit 1
  fi
  sleep 1
done

cd "${ROOT_DIR}"
.venv/bin/python -m verideploy.demo_workloads.demo \
  --api-url http://127.0.0.1:18000 \
  --agent-url http://127.0.0.1:18001 \
  --mcp-url http://127.0.0.1:18002/mcp
