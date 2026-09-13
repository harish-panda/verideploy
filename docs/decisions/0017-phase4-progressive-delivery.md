# ADR 0017: Evidence-driven progressive rollout state

## Status

Accepted

## Context

Kubernetes readiness proves that pods can serve traffic, but it does not prove that a
candidate is safe under real load. Phase 4 must compare runtime behavior, move traffic
gradually, stop unhealthy candidates and retain enough evidence to explain every
promotion or recovery decision.

## Decision

Use Argo Rollouts v1.10.0 for Kubernetes canary and blue-green execution. Keep the
VeriDeploy control-plane decision independent from controller status: it stores the
stable and candidate digests, explicit SLO thresholds, immutable metric observations,
traffic state, operator events and the final reason. A candidate passes only when error
rate, p95 latency, availability and sample count all satisfy their thresholds. Missing
sample volume fails closed. Failed analysis sets candidate traffic to zero; successful
analysis promotes automatically or waits for a separate approver.

The API enforces legal pause, resume, abort and rollback transitions. Production-style
manual approval requires an approver role and cannot be performed by the release creator.
Prometheus AnalysisTemplate resources mirror the same error-rate and p95 gates for a
real controller integration, while the deterministic API contract remains runnable
without an always-on Prometheus stack.

## Consequences

- Safe and unsafe outcomes are reproducible locally and retain metric plus actor evidence.
- Controller outages do not erase VeriDeploy's decision history.
- A single developer can demonstrate automation and human approval without a paid cluster.
- The namespace quota includes candidate surge capacity but workloads keep CPU and memory limits.
- Production traffic routing, long metric windows and high-availability Prometheus remain deployment-specific extensions.

## Verification

See `apps/api/tests/test_progressive_rollouts.py`, `deploy/rollouts/`,
`deploy/scripts/verify-rollouts.sh` and evidence entries E-0401 through E-0404.
