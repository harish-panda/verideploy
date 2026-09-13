# Phase 4 - Progressive Delivery and Runtime Decisions

## Goal

Prevent promotion of unhealthy releases and demonstrate safe recovery.

## Deliverables

Rolling, blue-green and canary definitions; Argo Rollouts; metric analysis; promotion/pause/abort/rollback; runtime evidence; and manual approvals where required.

## Implemented contract

- Deployment creation supports `rolling`, `canary` and `blue_green`; progressive strategies render digest-pinned Argo `Rollout` resources with rollback windows.
- A rollout starts only from a current approved release and a synchronized, runtime-verified deployment. Stable and candidate digests must differ.
- Metric observations persist error rate, p95 latency, availability, sample count, source, outcome and failed threshold names.
- Passing observations either promote automatically or pause for an approver. Failed observations abort automatically and restore candidate traffic to zero.
- Pause, resume, abort and rollback use explicit state-transition guards and append operator events.
- Manual promotion requires an approver role and a different actor from the release creator.
- Release detail and the portal show strategy, traffic weight, current step, thresholds and the latest reason.
- Prometheus-compatible rollout counters expose total, promoted and aborted outcomes without tenant labels.
- Argo Rollouts v1.10.0 is pinned in the local installer; Kustomize examples include canary, blue-green, Prometheus analysis and a three-revision rollback window.

## Exit Criteria

A safe canary is promoted and an unhealthy canary is stopped or rolled back with a complete evidence trail.

**Engineering result:** Passed on 2026-09-13. API tests prove automatic safe promotion,
automatic unsafe abort, explicit rollback, manual approval separation of duties and
tenant isolation. In kind, the Argo Rollouts controller and CRDs are healthy and both
example Rollouts reached `2/2` Available. Promoted and aborted portal screenshots are
retained; Harish's explanation and recorded narration remain learner-owned sign-off items.

## Proof

Strategy comparison, promotion and rollback recordings, graphs, and audit timeline.

```bash
./deploy/scripts/install-argo-rollouts.sh
./deploy/scripts/verify-rollouts.sh
kubectl apply -k deploy/rollouts
kubectl get rollout,analysisrun -n verideploy-local
.venv/bin/pytest apps/api/tests/test_progressive_rollouts.py -q
```

The operational procedure and failure modes are documented in
`docs/operations/PROGRESSIVE-DELIVERY.md`.
