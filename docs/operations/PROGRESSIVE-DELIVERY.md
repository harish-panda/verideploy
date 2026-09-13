# Progressive delivery runbook

Phase 4 separates three concepts: the Kubernetes `Rollout` moves traffic, an
`AnalysisTemplate` describes observations, and VeriDeploy retains the metric decision,
human action and recovery evidence. The local profile uses the official Argo Rollouts
v1.10.0 release and does not install Prometheus continuously.

## Bootstrap and validation

```bash
./deploy/scripts/install-argo-rollouts.sh
./deploy/scripts/verify-rollouts.sh
kubectl apply -k deploy/rollouts
kubectl wait --for=condition=available \
  rollout/verideploy-canary rollout/verideploy-blue-green \
  -n verideploy-local --timeout=120s
kubectl get rollout,analysisrun -n verideploy-local
```

The installer uses server-side apply because the large Rollout CRDs exceed the
client-side apply last-configuration annotation limit.

## Strategy behavior

- **Rolling:** Kubernetes replaces pods gradually with `maxUnavailable: 0` and `maxSurge: 1`.
- **Canary:** candidate traffic moves through 10%, analysis, 50%, manual pause and 100%.
- **Blue-green:** preview pods are analyzed before the active Service selector changes; automatic promotion is disabled.
- **Rollback window:** the last three revisions can be restored without repeating every rollout step.

The initial creation of an Argo `Rollout` establishes its first stable ReplicaSet. To
demonstrate progressive steps, update the pod template or image after that initial state.

## VeriDeploy decision proof

```bash
.venv/bin/pytest apps/api/tests/test_progressive_rollouts.py -q
```

The safe case records passing SLO values and reaches `promoted` with 100% candidate
traffic. The unsafe case records every failed threshold, reaches `aborted` with 0%
candidate traffic, and then records rollback to the stable digest. Manual blue-green
promotion proves developer denial, creator denial and approval by a separate approver.

## Failure recovery

1. Inspect `kubectl get rollout,analysisrun -n verideploy-local` and the VeriDeploy rollout detail.
2. If metrics fail, keep candidate traffic at zero and preserve the AnalysisRun.
3. Use the VeriDeploy rollback action with a reason; restore the stable Git revision.
4. Reapply the Git-managed manifest and verify the stable digest, readiness and metrics.
5. Retain rollout events, audit events, metric values and timestamps for the report.

## Sources

- Argo Rollouts analysis: https://argoproj.github.io/argo-rollouts/features/analysis/
- Canary strategy: https://argoproj.github.io/argo-rollouts/features/canary/
- Blue-green strategy: https://argoproj.github.io/argo-rollouts/features/bluegreen/
- Rollback windows: https://argoproj.github.io/argo-rollouts/features/rollback/
- Prometheus provider: https://argoproj.github.io/argo-rollouts/analysis/prometheus/
