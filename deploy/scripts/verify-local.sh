#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="verideploy-local"
command -v kubectl >/dev/null || { echo "kubectl is required; install it before verification." >&2; exit 1; }
kubectl rollout status deployment/verideploy-api --namespace "${NAMESPACE}" --timeout=30s
kubectl get deployment,service,pods,pvc --namespace "${NAMESPACE}"
kubectl get deployment verideploy-api --namespace "${NAMESPACE}" \
  -o jsonpath='desired={.spec.replicas} ready={.status.readyReplicas} updated={.status.updatedReplicas}{"\n"}'
kubectl port-forward --namespace "${NAMESPACE}" service/verideploy-api 18000:8000 >/tmp/verideploy-port-forward.log 2>&1 &
PORT_FORWARD_PID=$!
trap 'kill "${PORT_FORWARD_PID}" 2>/dev/null || true' EXIT
for _ in {1..20}; do
  if curl --fail --silent http://127.0.0.1:18000/health/ready >/dev/null; then
    curl --fail --silent http://127.0.0.1:18000/metrics | sed -n '1,24p'
    exit 0
  fi
  sleep 1
done
echo "The local API did not become ready; inspect /tmp/verideploy-port-forward.log." >&2
exit 1
