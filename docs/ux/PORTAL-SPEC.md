# Portal Information Architecture

## Navigation

Tenant selector; Dashboard; Projects; Workloads; Releases; Approvals; Policies; Audit; Administration.

## Core Screens

- **Dashboard:** blocked/warning/approved counts, recent releases, pending approvals and unhealthy deployments.
- **Release list:** workload, digest fragment, decision, stage, owner and time; accessible filters.
- **Release detail:** immutable identity header and timeline tabs for evidence, decision, approvals, deployment and audit.
- **Decision explanation:** mandatory failures first, then warnings; rule, severity, evidence, reason and remediation—never color alone.
- **Evidence viewer:** source, freshness, integrity, normalized result and downloadable original.
- **Approval:** decision summary, conflicts, expiry and explicit reason.
- **Rollout:** strategy, stable/preview versions, objective results, promote/abort controls.
- **Policy:** read/version/compare for MVP; visual authoring is deferred.

## UX and Accessibility

Destructive or promotion actions require clear consequence and confirmation. Loading, unavailable and stale states are distinct from pass/fail. Keyboard interaction, focus visibility, semantic headings, labels, contrast and responsive layouts are required. Mobile supports inspection and approval; complex policy/report views optimize for desktop.

