# Limitations and Future Scope

## Verified Semester Boundary

VeriDeploy is a local research prototype, not a production release platform. It proves
the release decision model, tenant boundaries, evidence normalization, controlled
delivery and explainable failure paths on one laptop. The evaluation does not establish
commercial availability, regulatory compliance or resistance to a fully compromised
host.

## Current Limitations

### Identity

The API validates signed, OIDC-compatible bearer claims, but the demonstration does not
run an external identity provider. Production use would require issuer discovery, key
rotation, group mapping, revocation behavior and administrative recovery procedures.

### Policy

The verified policy engine uses deterministic Python rules. OPA and Rego remain a future
adapter. Kyverno admission policies are not installed, so Kubernetes admission does not
provide an independent policy boundary in the current build.

### Evidence Producers

VeriDeploy validates and normalizes Syft, Trivy, Gitleaks, Cosign and SLSA-shaped reports.
The repository contains CI contracts and realistic fixtures, but it does not operate a
hosted scanner service or artifact registry. Scanner trust still depends on the producer
identity and workflow controls.

### Observability

Every VeriDeploy process exposes Prometheus-format request and process metrics, and a
built-in collector turns them into per-minute rollups, objectives and alerts that point
back to the most recent release (ADR 0026). Prometheus and Grafana are available only as an
optional compose profile; OpenTelemetry, Loki and a cluster Prometheus for the Argo Rollouts
analysis template are not installed. The collector runs inside the API process, telemetry
is kept for seven days, and demo releases report load-generator telemetry rather than
measurements of a real process. Canary analysis in the API still accepts submitted
measurements.

### Multi-Tenancy

The semester scope uses logical tenancy in one application and database. API scoping,
RBAC, quotas and PostgreSQL row-level security provide defense in depth. It does not
provide a cluster, node, encryption key or database instance per tenant. Inside an
organization, teams own projects and developers can change only their own team's services
(ADR 0025). Deployments of team-owned services name a namespace per team, but the local
cluster overlay does not create per-team namespaces, quotas or RBAC; Kubernetes workloads
share the local namespace for demonstration. CI service accounts are not team-scoped.

### Retention and Audit

Audit events are sealed into a per-organization hash chain that detects edits, deletions
and reordering, and can be exported and verified offline (ADR 0028). The chain is
tamper-evident, not tamper-proof: a consistent rewrite of the whole chain is caught only by
comparing with an earlier export, and there is no external ledger or signed timestamp. Events
stay unsealed for up to one background interval. Admins can prune raw scan reports past the
retention window, skipping legal holds; audit events are never deleted. The compliance report
is an indicative mapping, not a certification.

### Availability and Scale

The kind cluster has one control-plane node, and the retained proof profile runs one API
replica on SQLite. A separate HA overlay and Helm chart run several API replicas and workers
on PostgreSQL (ADR 0029); they were rendered and linted, and their behaviour was proven with
real processes, but not applied to a cluster in this phase. PostgreSQL itself is a single
instance without failover. A short load and worker-crash experiment is recorded in
`docs/evidence/LOAD-TEST.md` from one laptop; soak, chaos and geographic disaster recovery
tests are not done.

### Agentic Runtime

Agent and MCP profiles describe tools, scopes, memory, authorization and consent. The local
demonstration now runs a bounded release-advisor agent and a Streamable HTTP MCP server as
separate processes. The agent discovers and calls two read-only release-safety tools.

The reliable default is a deterministic offline composer. Ollama can optionally explain an
MCP result, but the project does not install a model or host an LLM gateway. The agent cannot
mutate releases, deploy workloads or execute arbitrary customer tools. Live tools read real
decisions through audience-bound MCP tokens and token exchange, and the agent screens for
prompt injection and guards model output (ADR 0030). Tokens use a shared HS256 key rather than
an external authorization server with asymmetric keys, the local profile leaves MCP
authentication optional and has no TLS termination, and injection screening is pattern-based.

## Future Enhancements

- Add an external OIDC provider and short-lived workload identity.
- Add OPA policy bundles and Kyverno admission policies as independent controls.
- Install Prometheus in kind so the Argo Rollouts analysis template queries live metrics, and
  add OpenTelemetry tracing and export.
- Use an object store with retention policy and signed evidence manifests.
- Add registry-backed image promotion and verified signature policy at admission.
- Add tenant-specific namespaces or clusters where stronger isolation justifies the cost.
- Add soak and chaos experiments, PostgreSQL failover and documented recovery objectives
  (a short load and worker-crash test exists in `docs/evidence/LOAD-TEST.md`).
- Add cloud deployment through Terraform after local behavior remains reproducible.
- Move token signing to an external authorization server with asymmetric keys, and add TLS
  termination for the MCP server.

These enhancements should preserve the current workload-neutral release model and avoid
autonomous production remediation without explicit policy and human authority.
