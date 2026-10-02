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

**Two-step sign-in is TOTP only** (ADR 0033): authenticator-app codes plus single-use
recovery codes, optional per member or required for the whole organization. It does not
offer WebAuthn or passkeys, which resist phishing, and a TOTP code can be phished in real
time. Secrets are sealed with one `VERIDEPLOY_MFA_ENCRYPTION_KEY`, and there is no key
rotation yet: changing the key makes every enrollment unreadable, so admins would have to reset
them. A member who loses both phone and codes depends on an admin confirming who they are
before resetting it. The password step itself still has no rate limiting, account lockout or
password reset (see T15 in the threat model); only the second step locks after five wrong codes.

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

### Personal Data and GDPR

The Compliance page does not map GDPR. GDPR governs how personal data is processed, not how
software is released, and only Articles 25 (data protection by design) and 32 (security of
processing) touch what VeriDeploy checks. The larger question is VeriDeploy's own handling of
personal data, which a customer would assess before using it.

**What it holds.**
- Members: name, email, role, a scrypt password hash, who created the account, created and
  last sign-in times.
- People as actors: the member's email is the actor ID on everything they do. It appears in
  audit events, release authors, approvals, team memberships, legal holds, alert
  acknowledgements and settings changes.
- Scan reports may contain names or emails of commit authors, depending on the producing tool.
- The browser keeps the session token and the tour's "seen" flag in `localStorage`.

**What it does not hold.** No IP addresses, user agents, location or device data, and no
end-user data from the services being released. Monitoring stores only aggregate counts and
latencies.

**Where it lives.** In the organization's own row-scoped database (PostgreSQL row-level
security). Self-hosted, the customer is the only controller. Offered as a service, VeriDeploy
would be a processor and need a data processing agreement, a sub-processor list and a region
choice; none of that exists.

**How long it is kept.**
- Raw scan reports are pruned after the evidence retention window (default 90 days), except
  under legal hold.
- Metric points are kept 7 days.
- Members are deactivated, never deleted; there is no erasure endpoint.
- Audit events are never deleted. The audit retention setting marks how far back reviews must
  reach, not when events are removed.

**The erasure conflict.** The audit chain hashes each event, including its actor ID. Erasing a
person's email from sealed events would break verification for every later event, so a right
to erasure request (Article 17) cannot be met by editing the audit trail. Article 17(3) can
allow records needed for legal obligations or legal claims to be kept, but that is a legal
judgement for the customer, not something the software can decide.

**The design that resolves it** (future work):
- Store an opaque, stable actor ID in events and the chain, and keep the ID-to-person mapping
  in a separate table.
- Erasure deletes or anonymises the mapping. The chain still verifies, and the events no
  longer identify the person.
- A variant is crypto-shredding: encrypt the identifying fields with a per-person key and
  delete the key.

**Also missing:**
- a member erasure workflow
- a data export for a person's own records (Article 15 and 20 requests)
- records of processing activities (Article 30)
- a breach notification procedure (Article 33's 72 hours)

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
- Add WebAuthn and passkeys alongside TOTP, MFA key rotation by re-encryption, and rate limiting
  on the password step; or delegate sign-in to an identity provider that enforces MFA.
- Pseudonymise audit actors (opaque IDs in the hash chain with an erasable mapping) and add
  member erasure and personal-data export, so GDPR requests can be met without breaking the
  audit chain.
- Move token signing to an external authorization server with asymmetric keys, and add TLS
  termination for the MCP server.

These enhancements should preserve the current workload-neutral release model and avoid
autonomous production remediation without explicit policy and human authority.
