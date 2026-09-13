# VeriDeploy Viva Guide

## Core Explanation

VeriDeploy is an evidence-driven DevSecOps control plane. It binds a release to a commit
and immutable artifact digest, validates evidence from security and delivery tools,
evaluates versioned rules, records an explainable decision and permits deployment only
when the decision remains current. Applications, AI agents and MCP servers share the
same lifecycle while workload-specific rules address their different risks.

## Questions and Answers

### 1 What problem does VeriDeploy solve

Delivery speed alone cannot show whether an artifact is vulnerable, signed, traceable,
properly authorized or healthy after deployment. VeriDeploy combines those signals into
one release case with rule-level reasons and an audit trail.

### 2 Why is this different from a normal CI pipeline

A CI pipeline runs jobs. VeriDeploy stores the evidence and decision as domain records,
applies a consistent policy across workloads, enforces tenant and approval boundaries,
and connects the decision to deployment and runtime verification.

### 3 Why use an immutable artifact digest

A tag can move. A digest identifies exact content. Binding the SBOM, vulnerability
report, signature, provenance, decision and deployed image to one digest prevents a
different artifact from inheriting another artifact's approval.

### 4 Why retain raw and normalized evidence

Normalized fields make deterministic policy practical. The original report supports
investigation and later reprocessing. VeriDeploy also stores a canonical hash so the
evidence identity can be checked.

### 5 What does fail closed mean here

Missing, stale, invalid or mismatched mandatory evidence cannot become a pass. The
release remains blocked or requires reevaluation until valid evidence exists.

### 6 Why use a modular monolith

The semester scope needs clear module boundaries without the operational cost of many
services. A modular monolith supports one deployment, one transaction boundary and
focused tests. Adapters can move out later if independent scaling becomes necessary.

### 7 How does multi-tenancy work

Every protected request carries a tenant identity. Services filter by tenant and verify
parent ownership. RBAC controls mutations, quotas limit resource use, tests attempt
cross-tenant access, and PostgreSQL row-level security protects tenant-owned tables for
a non-owner database role.

### 8 Why return 404 for another tenant's resource

A 403 response would confirm that the identifier exists. Returning the same 404 used
for a missing resource avoids leaking cross-tenant object existence.

### 9 Why add PostgreSQL row-level security

Application filters can contain defects. RLS provides a second boundary inside the
database. The application sets the tenant context for the transaction, and PostgreSQL
filters rows for the non-owner runtime role.

### 10 Why does the demonstration also use SQLite

SQLite provides a simple file-backed local profile and fast isolated tests. PostgreSQL
proves migrations and RLS. The two profiles serve different demonstration purposes.

### 11 What is an SBOM

An SBOM lists software components and their relationships. VeriDeploy accepts a Syft
CycloneDX document, validates producer and subject metadata, counts components and binds
the result to the release digest.

### 12 What does Trivy contribute

Trivy reports known vulnerabilities. VeriDeploy normalizes severity and fixability
counts. A critical vulnerability blocks the release under the demonstrated policy.

### 13 How are secrets handled

Gitleaks findings are normalized without storing matched secret text. Workload profiles
accept references such as `secret://...`, never raw secret values. Logs and evidence
responses avoid secret material.

### 14 What do Cosign and provenance prove

Signature verification establishes that an expected identity signed the artifact.
Provenance links the artifact to a builder and source process. VeriDeploy separately
checks the digest, verification result and expected identity metadata.

### 15 Why are policy rules versioned

A reviewer must know which logic produced a decision. Versioning supports reproducible
history and prevents later rule changes from silently rewriting an earlier conclusion.

### 16 Why show every failed rule instead of one score

A combined score can hide a mandatory failure. Rule-level results identify the failed
control, severity, observed evidence and exact remediation.

### 17 What prevents duplicate release creation

The release endpoint requires an idempotency key. Repeating the same key and payload
returns the original logical result. Reusing the key with another payload returns a
conflict.

### 18 How are background jobs made durable

Evaluation jobs are stored in the database with queued, running, succeeded or failed
state. The local dispatcher can resume from authoritative job records and returns safe
failure codes instead of internal exception details.

### 19 What is GitOps

Git stores desired deployment state. Argo CD reads the repository and reconciles the
cluster. VeriDeploy demonstrates a read-only deploy key, Kustomize rendering and a
`Synced` and `Healthy` Application result.

### 20 Why does Synced not mean Healthy

Synced means the live resource specification matches Git. Healthy describes observed
runtime condition. A matching Deployment can still have unavailable pods or failing
probes.

### 21 Why disable Argo CD pruning

Pruning is unnecessary for the semester demonstration and could remove resources during
an accidental manifest change. Self-healing remains enabled so managed fields return to
Git state.

### 22 Compare rolling canary and blue green delivery

Rolling delivery gradually replaces replicas. Canary delivery sends bounded traffic to
a candidate and evaluates metrics before promotion. Blue-green maintains active and
preview stacks and switches the Service after verification. Canary provides gradual
exposure, while blue-green offers a clear environment switch at higher temporary cost.

### 23 How does automatic rollback work

The progressive rollout stores stable and candidate digests with SLO thresholds. Failed
error-rate, latency, availability or sample-count checks abort the candidate, return
candidate traffic to zero and preserve a reasoned event trail.

### 24 Why require a separate approver

Separation of duties reduces the chance that one actor can submit and approve a risky
production change. The API checks role and actor identity before promotion.

### 25 How are AI agents different from normal applications

An agent can call tools, retain memory and act on data. Its profile therefore declares
capabilities, tool access, approval requirements, data classification, memory controls,
egress and telemetry.

### 26 What MCP risks does the policy address

The MCP profile checks HTTPS for remote transport, OAuth issuer and audience binding,
token-passthrough prohibition, user consent, task binding, tool scopes and telemetry.

### 27 Does VeriDeploy execute AI tools

No. It evaluates the release profile and evidence. Arbitrary tool execution would create
a separate sandboxing and authorization problem outside the semester scope.

### 28 What do the metrics prove

The metrics expose aggregate releases, decisions, deployments and rollout outcomes.
They omit tenant IDs and artifact values to reduce sensitive data exposure and label
cardinality.

### 29 What are the most important limitations

The prototype has one local cluster, no external identity provider, no OPA or Kyverno
runtime, no complete observability stack, no hosted scanner service and no independent
immutable audit ledger.

### 30 What is the main project outcome

The project proves that a workload-neutral release case can prevent unsafe deployment,
explain the reason, retain supporting evidence and react to unhealthy runtime behavior
using mostly free local infrastructure.

## Demonstration Failure Questions

If the live demo fails, describe the expected state before changing it. Check the portal
API target, API readiness, pod logs, PVC, Argo CD Application condition and current Git
revision. Use the retained screenshots and command transcript only after explaining the
live failure honestly.
