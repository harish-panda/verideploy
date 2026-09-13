# Final Presentation Content

## Slide 1 Project Title

**VeriDeploy**

Evidence-Driven DevSecOps Release Safety for Cloud-Native and Agentic Workloads

Harish | MCA Final Semester Project | 2026

**Speaker focus:** One release decision connects security evidence, workload authority
and runtime health.

## Slide 2 Problem Definition

**Title:** Fast delivery can promote an unsafe artifact

- Scanner, signature, approval and runtime results live in separate tools.
- A passing pipeline can still use missing, stale or mismatched evidence.
- Mutable tags weaken the link between scanned and deployed content.
- Agent tools and MCP authorization add authority that ordinary application checks miss.

**Visual:** Fragmented evidence sources converging on an unsafe deployment, with the
release gate highlighted as the missing control.

## Slide 3 Project Objectives and Boundary

**Title:** One release case for three workload types

- Application, AI agent and MCP server profiles share one lifecycle.
- Every release binds commit, artifact digest, evidence and policy version.
- Rule results explain approval, warning or block with remediation.
- Approved releases enter local Kubernetes delivery and runtime verification.

**Boundary:** Local research prototype. No arbitrary agent execution, commercial
compliance claim or multi-cloud production service.

## Slide 4 Implemented Architecture

**Title:** Local control plane with GitOps delivery

- React portal calls the tenant-scoped FastAPI API.
- SQLAlchemy uses SQLite for the simple profile and PostgreSQL for migration and RLS proof.
- GitHub stores source and desired state.
- Argo CD reads Git through a read-only deploy key and reconciles Kustomize into kind.
- Argo Rollouts manages canary and blue-green resources.
- A bounded release-advisor agent discovers and calls a read-only Streamable HTTP MCP server.

**Visual:** Left-to-right deployment architecture based on `docs/diagrams/DEPLOYMENT.md`.

## Slide 5 Release Decision Flow

**Title:** Artifact identity remains intact through deployment

1. Register tenant, project and workload profile.
2. Create an idempotent release with commit SHA and immutable digest.
3. Ingest and normalize evidence bound to the same digest.
4. Evaluate versioned supply-chain and workload rules.
5. Create desired state only for a current approved decision.
6. Verify rollout, readiness, observed digest and telemetry.

**Visual:** Six-stage sequence with a blocked branch before deployment.

## Slide 6 Supply Chain Evidence

**Title:** Five evidence types answer different trust questions

- CycloneDX SBOM identifies components.
- Trivy reports known vulnerabilities and fixability.
- Gitleaks reports secret findings without storing the matched secret.
- Cosign reports signature verification and signer identity.
- SLSA provenance links the artifact to its builder and source subject.

**Safety invariant:** Evidence for another digest never authorizes this release.

## Slide 7 Controlled Delivery

**Title:** Runtime evidence can stop a previously approved release

- Rolling replaces replicas gradually with bounded surge.
- Canary evaluates error rate, p95 latency, availability and sample count.
- Blue-green verifies preview before switching active traffic.
- Failed SLO evidence aborts the candidate and preserves the stable digest.
- Manual promotion enforces approver role and separation of duties.

**Visual:** Strategy comparison with safe promotion and unsafe abort paths.

## Slide 8 Agent and MCP Safety

**Title:** Agentic workloads add authority to the release boundary

**AI agent controls**

- Declared capabilities and tool scopes
- Human approval for high-impact tools
- Bounded memory, encryption, data classification and egress

**MCP server controls**

- HTTPS and current protocol declaration
- OAuth issuer and audience validation
- No token passthrough, explicit consent and task binding

**Live proof:** Three separate processes report ready. The agent negotiates protocol
`2026-07-28`, discovers two tools and calls `assess_release_readiness` for safe and blocked
examples. The default answer composer is deterministic; Ollama remains optional.

## Slide 9 Multi-Tenant Defense

**Title:** Tenant isolation uses application and database boundaries

- Signed tenant and role claims at the API boundary
- Tenant filters and parent ownership checks in service methods
- Non-leaking 404 behavior for another tenant's identifier
- Tenant quotas and admin-only configuration
- PostgreSQL RLS proved with a non-owner role

**Limit:** The local Kubernetes demonstration does not provide a namespace or cluster per tenant.

## Slide 10 Verified Results

**Title:** Defined safety and delivery scenarios passed

- 133 API tests with 96 percent statement coverage
- 2 PostgreSQL migration and RLS tests
- 6 portal component tests and 5 live browser tests
- Safe baseline approved and canary promoted
- Critical vulnerability blocked before deployment
- Unsafe runtime metrics aborted candidate traffic
- Argo CD reported `Synced`, `Healthy` and `Succeeded`

**Visual:** Simple numeric evidence chart, not a decorative dashboard.

## Slide 11 Limitations and Future Work

**Title:** Production controls remain outside the semester prototype

Current limits include one local cluster, no external OIDC provider, deterministic Python
policy instead of OPA, no Kyverno admission layer, no hosted scanners and no complete
Prometheus, Grafana or OpenTelemetry stack.

Future work should add those controls as separate profiles, use registry-backed promotion,
sign evidence manifests and choose tenant-specific namespaces or clusters when the risk
justifies the cost.

## Slide 12 Conclusion and Demonstration

**Title:** VeriDeploy prevents defined unsafe releases with explainable evidence

- One release case connects source, artifact, policy and runtime observations.
- Workload-specific rules support applications, agents and MCP servers.
- GitOps and progressive delivery preserve traceable promotion and recovery.
- The local build provides reproducible academic and interview evidence.

**Live sequence:** Safe release, blocked release, aborted canary, agent profile, MCP profile,
tenant proof and Argo CD status.
