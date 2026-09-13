# API Resource Contract

Base path: `/api/v1`. JSON APIs use OIDC bearer identity, tenant context derived from authorized membership, correlation IDs, idempotency keys for mutations and RFC 9457-style problem responses.

The resource list below is the target contract. The current implementation accepts validated bearer tokens, with `X-Tenant-ID` and `X-Actor-ID` available only in development mode. It exposes tenant-scoped project, workload, release, evidence, evaluation, decision, deployment and audit resources beneath the base path.

## Resources

- `GET /me`, `GET /tenants`, `GET /tenants/{tenantId}/members`
- `GET|POST /tenants/{tenantId}/projects`
- `GET|POST /tenants/{tenantId}/workloads`
- `GET /workloads`, `GET /workloads/{workloadId}`
- `GET|POST /tenants/{tenantId}/releases`
- `GET /tenants/{tenantId}/releases/{releaseId}`
- `POST /.../releases/{releaseId}/evidence`
- `POST /.../releases/{releaseId}/evaluations`
- `GET /.../releases/{releaseId}/decisions`
- `POST /.../decisions/{decisionId}/approvals`
- `POST /.../releases/{releaseId}/deployments`
- `GET /.../deployments/{deploymentId}`
- `POST /.../deployments/{deploymentId}/sync`
- `POST /.../deployments/{deploymentId}/verify`
- `GET /.../deployments/{deploymentId}/verifications`
- `POST /.../deployments/{deploymentId}/rollouts`
- `GET /.../rollouts/{rolloutId}`
- `POST /.../rollouts/{rolloutId}/analyses`
- `POST /.../rollouts/{rolloutId}/actions`
- `POST /.../rollouts/{rolloutId}/approve`
- `GET /tenants/{tenantId}/policies`
- `GET /tenants/{tenantId}/audit-events`
- `GET|PATCH /tenant-controls`, `GET /retention-preview`
- `GET /.../releases/{releaseId}/evidence-bundle`
- `GET /health/live`, `GET /health/ready`, `GET /metrics`

Phase 3 delivery mutations are intentionally narrow. A deployment can be created only
when the release has a current, approved decision for the current evidence revision.
The create response contains the rendered digest-pinned Kubernetes manifest and a
deterministic `gitops_revision`. Sync records reconciliation; verify records named
runtime checks (`rollout_complete`, `readiness`, `image_digest`, `telemetry`) and
sets `healthy` only when all checks pass and the observed image digest matches the
approved digest. Failed checks are retained and set the deployment to `degraded`.
All deployment reads and writes are tenant scoped.

Phase 4 progressive delivery accepts only a verified canary or blue-green deployment
whose release decision is still current and approved. A rollout retains its stable and
candidate digests, SLO thresholds, traffic weight and state. Metric analysis is
fail-closed: error rate, p95 latency, availability and minimum sample count must all
pass. A failure aborts candidate traffic; a pass promotes automatically or enters
`awaiting_approval`. Pause, resume, abort and rollback transitions require a reason.
Manual approval accepts only platform-admin, tenant-admin or approver identities and
rejects the original release creator to preserve separation of duties.

Phase 5 validates `profile` by workload type before persistence. Applications declare
service exposure and identity; AI agents declare model, capability, tool, scope, memory
and telemetry boundaries; MCP servers declare protocol, transport, HTTPS endpoint,
authorization, consent and task binding. New releases add `phase5-workload-v1` rule
results to the same decision object for every workload type. Tenant admins may change bounded
quotas and retention windows. Retention preview is read-only. On PostgreSQL, non-owner
roles are additionally filtered by tenant RLS policies.

## Contract Rules

IDs alone never authorize access. List endpoints paginate and filter. Mutations return resource/version identifiers. Webhooks authenticate issuer and bind repository/workload/digest. Errors distinguish unauthorized, forbidden, conflict, invalid transition, unavailable dependency and failed policy. OpenAPI becomes executable source of truth in Phase 1.

Current `POST /releases` requests require an `Idempotency-Key` of 8 to 128 URL-safe characters. An identical retry returns the original release with `Idempotency-Replayed: true`. Reusing the key for a different request returns `409 idempotency_key_reused`. Keys are isolated by tenant and operation.

Current `GET /releases` returns the authenticated tenant's release cases newest first. `GET /releases/{releaseId}` includes evidence and versioned decisions for portal inspection.

Bearer tokens must provide valid `iss`, `aud`, `exp`, `sub`, `tenant_id` and `role` claims. Viewer identities are read-only. CI identities can submit releases and evidence but cannot modify the project or workload registry.

`POST /releases/{releaseId}/evaluation-jobs` accepts evaluation work with `202`; `GET /jobs/{jobId}` returns tenant-scoped queued, running, succeeded or failed state. Failures expose stable codes rather than internal exception text.
