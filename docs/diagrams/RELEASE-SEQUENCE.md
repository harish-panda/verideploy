# Release Decision and Delivery Sequence

```mermaid
sequenceDiagram
    title Evidence-driven release flow
    participant Developer
    participant Portal
    participant ControlPlane
    participant Worker
    participant SecurityTools
    participant PolicyEngine
    participant GitOps
    participant Kubernetes
    participant Telemetry

    Developer->>Portal: Submit tenant release
    Portal->>ControlPlane: Create release with digest
    ControlPlane-->>Portal: Release accepted
    ControlPlane-)Worker: Request evidence evaluation
    Worker->>SecurityTools: Generate and verify evidence
    SecurityTools-->>Worker: Evidence reports
    Worker->>PolicyEngine: Evaluate policy snapshot
    PolicyEngine-->>Worker: Rule results and outcome
    Worker->>ControlPlane: Persist decision and audit
    ControlPlane-->>Portal: Explain decision
    Portal-->>Developer: Approved warning or blocked
    ControlPlane->>GitOps: Promote approved digest
    GitOps->>Kubernetes: Reconcile desired state
    Kubernetes-->>Telemetry: Emit health signals
    Worker->>Telemetry: Query verification window
    Telemetry-->>Worker: Objective results
    Worker->>GitOps: Promote or roll back
    Worker->>ControlPlane: Finalize deployment evidence
```

