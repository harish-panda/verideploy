# Software Requirements Specification

## Actors

- **Platform administrator:** manages tenants, shared integrations and global policies.
- **Tenant administrator:** manages tenant members, projects, policies and environments.
- **Developer:** registers workloads, submits releases and investigates failures.
- **Approver:** approves or rejects releases requiring human review; cannot approve a release they submitted.
- **Auditor/viewer:** reads evidence, decisions and audit history without mutation rights.
- **CI identity:** uploads evidence only for its bound repository, tenant and workload.
- **Deployment controller:** consumes deployable decisions and reports rollout state.

## Functional Requirements

- **FR-01 Identity:** authenticate human and workload identities through OIDC-compatible tokens.
- **FR-02 Authorization:** enforce tenant-scoped RBAC on every protected operation.
- **FR-03 Registry:** manage tenant projects, environments and application/agent/MCP workload profiles.
- **FR-04 Release:** create an immutable release case bound to commit and artifact digest.
- **FR-05 Evidence:** ingest, validate, hash, timestamp and retain original plus normalized evidence.
- **FR-06 Checks:** support SBOM, vulnerability, secret, signature, provenance, test, policy and health evidence.
- **FR-07 Policy:** evaluate versioned global and tenant policy snapshots deterministically.
- **FR-08 Decision:** return APPROVED, WARNING, BLOCKED or APPROVAL_REQUIRED with every rule result and remediation.
- **FR-09 Approval:** enforce authorized, expiring, separation-of-duty approvals and audited exceptions.
- **FR-10 Deployment:** allow only deployable decisions to request rolling, blue-green or canary delivery.
- **FR-11 Verification:** record runtime objectives and promote, pause, abort or roll back accordingly.
- **FR-12 Audit:** append actor, tenant, correlation ID, action, target, time and outcome for material events.
- **FR-13 Portal/report:** display and export tenant-scoped release timelines and evidence bundles.
- **FR-14 Idempotency:** safely accept duplicate CI callbacks, evidence uploads and deployment reports.
- **FR-15 Agentic profiles:** declare agent/MCP tools, endpoints, secrets, permissions and data access for policy checks.

## Non-Functional Requirements

- **NFR-01 Security:** deny missing tenant context; fail closed for mandatory missing/stale/invalid evidence.
- **NFR-02 Isolation:** no cross-tenant reads, writes, reports, cache keys, object paths or deployment mutations.
- **NFR-03 Explainability:** every decision exposes rule version, input evidence, result and reason.
- **NFR-04 Integrity:** releases, artifacts and evidence use content identifiers/hashes; decisions are append-only versions.
- **NFR-05 Availability:** local demo recovers from worker, scanner and cluster restarts without losing authoritative records.
- **NFR-06 Performance:** typical cached decision retrieval under 1 second; local evaluation target under 30 seconds excluding scanners/deployments.
- **NFR-07 Observability:** structured logs, metrics and traces carry tenant-safe correlation IDs.
- **NFR-08 Portability:** core development runs with Docker Compose; delivery demonstration runs on kind.
- **NFR-09 Resource limit:** full demo is designed for 18 GB RAM and 69 GiB available disk; profiles prevent all tools running unnecessarily.
- **NFR-10 Maintainability:** modular-monolith boundaries, typed contracts, migrations, tests and ADR-backed decisions.
- **NFR-11 Accessibility:** portal supports keyboard navigation, visible focus, meaningful labels and WCAG-oriented contrast.
- **NFR-12 Privacy:** never log token/secret values; redact sensitive scanner output before user display.

## Release Preconditions

A decision requires tenant, project, workload, environment, commit SHA, immutable artifact digest, policy version and evidence freshness. Mandatory unavailable checks cannot be interpreted as passes.

## Acceptance Scenarios

1. Safe application evidence results in approval and controlled deployment.
2. Critical vulnerability or leaked secret blocks deployment with remediation.
3. Digest/evidence mismatch blocks the release.
4. Over-privileged MCP or agent capability violates workload policy.
5. Tenant Alpha cannot view or change Tenant Beta data or deployment paths.
6. Unhealthy canary/preview is aborted or rolled back.
7. Duplicate evidence submission produces one logical result.

