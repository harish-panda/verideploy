# Deployment Diagram

```mermaid
flowchart LR
    user[Operator browser]
    github[Private GitHub repository]
    actions[GitHub Actions]

    subgraph mac[Harish Mac]
        portal[React portal]
        compose[Docker Compose API]
        composeAgent[Release advisor agent]
        composeMcp[Release safety MCP server]
        postgres[(PostgreSQL 17)]

        subgraph kind[kind cluster]
            argocd[Argo CD 3.5.2]
            service[Kubernetes Service]
            api[VeriDeploy FastAPI]
            jobs[Durable evaluation jobs]
            pvc[(SQLite PVC 1 GiB)]
            rollouts[Argo Rollouts 1.10.0]
            agent[Release advisor agent]
            mcp[MCP Streamable HTTP]
        end
    end

    user -->|HTTPS or local HTTP| portal
    portal -->|Tenant scoped API calls| service
    service --> api
    api --> jobs
    api --> pvc
    compose --> postgres
    composeAgent -->|MCP tool discovery and call| composeMcp
    portal -->|Health and bounded run| composeAgent
    actions -->|Evidence reports| api
    argocd -->|Read only Git pull| github
    argocd -->|Kustomize reconcile| api
    argocd -->|Kustomize reconcile after Git push| agent
    argocd -->|Kustomize reconcile after Git push| mcp
    rollouts -->|Canary and blue green state| api
    agent -->|Read only MCP call| mcp
    api -->|Label free metrics| user
```

## Boundary Notes

- Docker Compose proves PostgreSQL persistence and migration behavior.
- The kind profile proves Kubernetes delivery, PVC persistence, Argo CD reconciliation and Argo Rollouts resources.
- The portal reaches one configured API target at a time. The browser does not receive cluster credentials.
- The agent reaches the MCP server through its service address. The portal never calls MCP JSON-RPC directly.
- The agent and MCP server share the application image but run as separate processes, Deployments and Services.
- Direct local Kustomize proof is complete. Argo CD will reconcile the two new resources after
  their commits are pushed to the private repository.
- Argo CD holds a repository scoped read-only deploy key. GitHub does not receive a Kubernetes credential.
- The diagram shows the two local runtime profiles together for explanation. They are not required to run simultaneously during every demonstration.
