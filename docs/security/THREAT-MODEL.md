# Threat Model

## Assets and Trust Boundaries

Assets: identities, tenant data, source/artifact identity, evidence, policies, approvals, cluster credentials, GitOps paths and audit history. Boundaries exist between browser/API, CI/API, API/worker, platform/integrations, tenant namespaces and evidence storage.

## Threat Register

- **T01 Cross-tenant access:** guessed IDs or missing filters. Control: tenant context, parent checks, per-query scoping, PostgreSQL RLS for non-owner roles, quotas and negative tests.
- **T02 Forged evidence:** fabricated report or identity. Control: trusted issuer/repository binding, schema validation, hashes and provenance.
- **T03 Digest substitution:** scanned artifact differs from deployed artifact. Control: immutable digest throughout evidence, decision, GitOps and runtime verification.
- **T04 CI compromise:** workflow changes weaken checks. Control: protected workflows/branches, least privilege, OIDC and provenance policy.
- **T05 Secret disclosure:** repository, logs or evidence leaks credentials. Control: Gitleaks, redaction, references, masked logs and short-lived credentials.
- **T06 Privilege escalation:** user/service account exceeds role, or a developer changes another team's service. Control: deny-by-default RBAC, team ownership enforced on every release, evidence, deployment and rollout write with audited refusals (ADR 0025), separation of duties and least-privilege Kubernetes accounts. Gap: CI service accounts are organization-wide, not team-scoped.
- **T07 Agent/MCP overreach:** excessive tools, unsafe memory, token passthrough, missing consent or unbound tasks. Control: typed capability manifests, tool/scopes, high-impact approval, HTTPS/OAuth checks, issuer/audience binding, memory limits, consent, task binding and workload-specific gates. The runnable MCP server accepts only MCP-audience tokens and reaches the API by RFC 8693 exchange for a viewer-role token that names it as actor; the agent calls only allowlisted read-only tools and fails closed (ADR 0030). Gap: HS256 means the MCP server holds the signing key; production needs asymmetric keys.
- **T16 Prompt injection:** instructions hidden in questions, tool results or model output steer the agent. Control: tool choice from structured fields only, injection screening with reporting, fenced data for any model, an output guard that keeps the structured recommendation, and a 22-case red-team suite (ADR 0030). Gap: pattern screening can miss new phrasing; the structural controls do not depend on it.
- **T08 Policy bypass:** stale policy or direct deployment. Control: policy snapshot, signed decision, protected GitOps path and Kyverno admission defense.
- **T09 Approval abuse:** self-approval or replay. Control: distinct approver, expiry, nonce/version and audit.
- **T10 Replay/duplicate callback:** old evidence changes current release. Control: idempotency, release/digest binding, timestamp and freshness.
- **T11 Audit tampering:** history edited or deleted. Control: append-only application behavior, a per-organization SHA-256 hash chain with a head record that detects edits, deletions, reordering and truncation, verification in the API and portal, and exports that verify offline (ADR 0028). Gap: a consistent rewrite of the whole chain by someone with database access is detected only against an earlier export; there is no external ledger or signed timestamp.
- **T12 Resource exhaustion:** scans/logs exhaust laptop or tenant quota. Control: job limits, retention, quotas, resource profiles and cleanup.
- **T13 Dependency compromise:** malicious package/tool image. Control: pinned versions/digests, dependency review, SBOM and verified official sources.
- **T14 SSRF/path injection:** supplied URLs/paths reach internal resources. Control: validated registries/repositories, allowlists, no arbitrary server-side fetch. Monitoring health and metrics URLs (ADR 0026) are the one server-side fetch: they must be credential-free http(s) URLs on a host in `VERIDEPLOY_MONITORING_ALLOWED_HOSTS`, re-checked on every request, with no redirects, a three-second timeout, a 1 MB read limit and only status codes stored.
- **T15 Credential guessing or disclosure:** online password guessing, account enumeration, stolen hashes or a forged session token. Control: scrypt hashes with per-user salts, identical `401` responses and constant scrypt cost for unknown accounts, audited failed sign-ins, tenant RLS on `users`, and startup refusal of the default signing secret outside development. Organizations are created only by a platform admin (no self-service sign-up), and the seeded admin's documented default password is used only in development and refused elsewhere (ADR 0024). Deactivating a member or suspending an organization is checked on every request, so it revokes existing tokens at once (ADR 0025). Gap: no rate limiting, lockout, password reset or per-token revocation after a password change yet, and a development install shares a known admin password until it is changed.

## Security Verification

Each threat maps to a repeatable negative test and evidence ID. The demo is isolated and uses intentionally vulnerable fixtures only; no real secrets or unauthorized targets.
