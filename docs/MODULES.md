# Planned Modules

1. **Identity, Tenancy, and Access** — manages tenants, memberships, roles, and tenant-scoped authorization.
2. **Project and Workload Registry** — registers applications, AI agents, and MCP servers with ownership, artifact, capability, and environment metadata.
3. **Release Orchestration** — tracks release states and controls evaluation, approval, promotion, rejection, and rollback.
4. **Evidence Collection and Normalization** — ingests CI, scanner, signature, policy, approval, deployment, and telemetry results while retaining original reports.
5. **Supply-Chain Security** — coordinates SBOM, vulnerability, secret, signing, and provenance checks.
6. **Policy and Decision Engine** — evaluates versioned global and tenant policies and returns rule-level approved, warning, or blocked explanations.
7. **Risk Explanation** — summarizes severity and uncertainty without overriding mandatory policy gates.
8. **Approval Workflow** — handles approvals, rejection reasons, separation of duties, expiration, and audited exceptions.
9. **Deployment Strategy Controller** — coordinates rolling, blue-green, and canary delivery through Kubernetes/GitOps adapters.
10. **Runtime Verification and Observability** — consumes health, latency, error, saturation, and security signals for promotion or rollback.
11. **Portal, Reports, and Audit** — provides dashboards, release timelines, evidence drill-down, reports, and audit history.
12. **Integration Adapters** — isolates GitHub, scanners, policies, registries, Kubernetes, GitOps, and telemetry from core logic.

