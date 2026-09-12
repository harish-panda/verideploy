# ADR 0009: Resource-Limited kind Cluster

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Use one single-control-plane kind cluster with two tenant namespaces and resource quotas. Activate Argo, observability and scanners through documented profiles rather than running everything continuously.

## Consequences

The environment is free and reproducible on the Mac. It does not prove cloud availability or node-failure resilience; those are documented limitations and optional Terraform extensions.

