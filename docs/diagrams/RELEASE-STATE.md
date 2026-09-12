# Release State Machine

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> EvidencePending: submit
    EvidencePending --> Evaluating: mandatory evidence ready
    EvidencePending --> Blocked: evidence unavailable or invalid
    Evaluating --> Blocked: mandatory rule fails
    Evaluating --> Warning: warnings allowed
    Evaluating --> ApprovalRequired: human gate required
    Evaluating --> Approved: all gates pass
    Warning --> ReadyToDeploy: policy permits
    ApprovalRequired --> ReadyToDeploy: authorized approval
    ApprovalRequired --> Blocked: rejected or expired
    Approved --> ReadyToDeploy: decision active
    ReadyToDeploy --> Deploying: deployment requested
    Deploying --> Verifying: rollout available
    Deploying --> Failed: deployment error
    Verifying --> Promoted: objectives pass
    Verifying --> RolledBack: objectives fail and recovery succeeds
    Verifying --> Failed: recovery fails
    Blocked --> [*]
    Promoted --> [*]
    RolledBack --> [*]
    Failed --> [*]
```

