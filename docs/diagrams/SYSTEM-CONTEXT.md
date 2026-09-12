# System Context

```mermaid
flowchart LR
    subgraph client ["Users"]
        developer[Developer]
        approver[Approver]
        auditor[Auditor]
    end
    subgraph gateway ["Access Layer"]
        portal[VeriDeploy Portal]
    end
    subgraph service ["VeriDeploy"]
        controlPlane[Control Plane]
        worker[Evidence Worker]
    end
    subgraph datastore ["Platform Data"]
        postgres[PostgreSQL]
        evidenceStore[Evidence Store]
    end
    subgraph external ["Delivery and Security Systems"]
        github[GitHub Actions]
        scanners[Security Tools]
        gitops[GitOps and Kubernetes]
        telemetry[Telemetry Stack]
    end
    subgraph async ["Job Infrastructure"]
        jobQueue[Redis Job Queue]
    end

    developer -->|"HTTPS"| portal
    approver -->|"HTTPS"| portal
    auditor -->|"HTTPS"| portal
    portal -->|"Tenant API"| controlPlane
    controlPlane -->|"Reads and writes"| postgres
    controlPlane -->|"Stores reports"| evidenceStore
    controlPlane -.->|"Produces jobs"| jobQueue
    worker -.->|"Consumes jobs"| jobQueue
    worker -->|"Writes results"| postgres
    worker -->|"Stores reports"| evidenceStore
    controlPlane -.->|"GitHub: Receives evidence"| github
    worker -.->|"Tools: Runs checks"| scanners
    controlPlane -.->|"GitOps: Requests delivery"| gitops
    worker -.->|"Telemetry: Reads health"| telemetry
```

