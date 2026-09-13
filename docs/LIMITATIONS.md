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

The API exposes Prometheus-compatible metrics without tenant labels. A Prometheus server,
Grafana dashboard, OpenTelemetry collector and Loki stack are not installed. Runtime
verification accepts telemetry evidence through the API instead of querying a complete
observability backend.

### Multi-Tenancy

The semester scope uses logical tenancy in one application and database. API scoping,
RBAC, quotas and PostgreSQL row-level security provide defense in depth. It does not
provide a cluster, node, encryption key or database instance per tenant. Kubernetes
workloads share the local namespace for demonstration.

### Retention and Audit

Retention preview is read-only. Automatic deletion, legal hold and archival are not
implemented. Audit events are append-only through the application interface, but the
prototype does not use an external immutable ledger or independently signed audit log.

### Availability and Scale

The kind cluster has one control-plane node. The API and database do not run in a
high-availability topology. Load, soak, chaos and geographic disaster recovery tests are
outside the semester experiment.

### Agentic Runtime

Agent and MCP profiles describe tools, scopes, memory, authorization and consent. The local
demonstration now runs a bounded release-advisor agent and a Streamable HTTP MCP server as
separate processes. The agent discovers and calls two read-only release-safety tools.

The reliable default is a deterministic offline composer. Ollama can optionally explain an
MCP result, but the project does not install a model or host an LLM gateway. The agent cannot
mutate releases, deploy workloads or execute arbitrary customer tools. The MCP endpoint also
lacks production OAuth and TLS termination and must remain local.

## Future Enhancements

- Add an external OIDC provider and short-lived workload identity.
- Add OPA policy bundles and Kyverno admission policies as independent controls.
- Run Prometheus, Grafana and OpenTelemetry as an optional resource profile.
- Use an object store with retention policy and signed evidence manifests.
- Add registry-backed image promotion and verified signature policy at admission.
- Add tenant-specific namespaces or clusters where stronger isolation justifies the cost.
- Add load tests, chaos experiments and documented recovery objectives.
- Add cloud deployment through Terraform after local behavior remains reproducible.
- Add authenticated MCP access, prompt-injection evaluation and constrained runtime tool authorization.

These enhancements should preserve the current workload-neutral release model and avoid
autonomous production remediation without explicit policy and human authority.
