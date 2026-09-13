#!/usr/bin/env bash
set -euo pipefail

readonly ARGOCD_VERSION="v3.5.2"
readonly NAMESPACE="argocd"
readonly INSTALL_URL="https://raw.githubusercontent.com/argoproj/argo-cd/${ARGOCD_VERSION}/manifests/install.yaml"

command -v kubectl >/dev/null || {
  echo "kubectl is required; install it before installing Argo CD." >&2
  exit 1
}

kubectl get namespace "${NAMESPACE}" >/dev/null 2>&1 || kubectl create namespace "${NAMESPACE}"
kubectl apply --namespace "${NAMESPACE}" --server-side --force-conflicts --filename "${INSTALL_URL}"

kubectl rollout status deployment/argocd-server --namespace "${NAMESPACE}" --timeout=180s
kubectl rollout status deployment/argocd-repo-server --namespace "${NAMESPACE}" --timeout=180s
kubectl rollout status deployment/argocd-redis --namespace "${NAMESPACE}" --timeout=180s
kubectl rollout status statefulset/argocd-application-controller --namespace "${NAMESPACE}" --timeout=180s

kubectl get deployments,statefulsets,pods --namespace "${NAMESPACE}"
kubectl get deployment argocd-server --namespace "${NAMESPACE}" \
  --output jsonpath='image={.spec.template.spec.containers[0].image}{"\n"}'
