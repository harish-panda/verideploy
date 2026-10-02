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
- `GET /users/directory`, `PATCH /users/{userId}`, `PATCH /organizations/{organizationId}`
- `GET|POST /teams`, `GET /teams/{teamId}`, `POST /teams/{teamId}/members`,
  `PATCH|DELETE /teams/{teamId}/members/{userId}`
- `GET /projects` (catalog), `PATCH /projects/{projectId}` (owning team)
- `GET /releases/stats`, `GET /audit-events/stats`, `GET /inbox` (ADR 0027)
- `GET /audit-events/verify`, `GET /audit-events/export?format=json|csv`,
  `PUT /releases/{releaseId}/legal-hold`, `POST /retention/apply`,
  `GET /compliance/report?framework=nist-ssdf|soc2|iso-27001|pci-dss|hipaa|eu-cra|ai-governance&team_id=` (ADR 0028, ADR 0032); each control lists its rule findings and platform `checks`, and the report adds `scope`, `note` and `platform_checks`
- `GET /system/status` (super admins; ADR 0029)
- `POST /auth/mcp-token`, `POST /auth/token-exchange` (RFC 8693, JSON body; ADR 0030)
- Two-step sign-in (ADR 0033): `POST /auth/login` returns either a session or
  `{mfa_required, mfa_token, expires_at}`; `POST /auth/mfa/verify` (challenge + code or recovery
  code); `GET /auth/mfa`; `POST /auth/mfa/setup`, `/auth/mfa/enable`, `/auth/mfa/disable`;
  `POST /users/{id}/mfa/reset` (admins, not their own); `PATCH /tenant-controls` accepts
  `require_mfa`. Sessions carry `amr`; errors `401 mfa_session_required`, `403
  mfa_enrollment_required`, `429 mfa_locked`
- `GET /monitoring/services`, `POST /monitoring/runtime-lab`, `GET /monitoring/alerts`,
  `POST /monitoring/alerts/{alertId}/acknowledge`
- `GET /workloads/{workloadId}/monitoring?window=1h|6h|24h|7d`,
  `PUT /workloads/{workloadId}/monitor`, `POST /workloads/{workloadId}/metrics`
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

Teams and ownership (ADR 0025). A project may name an owning team (`team_id`). Developers
may create or change a project's workloads, releases, evidence, evaluations, deployments and
rollouts only as active members of that team; otherwise the API returns `403` with
`team_membership_required`, or `team_ownership_required` for a shared project when the
organization requires ownership. Admins, approvers, viewers (read-only) and CI identities are
not team-scoped. `PATCH /users/{userId}` accepts `role` and `is_active`; admins cannot change
their own account or a super admin. `PATCH /organizations/{organizationId}` accepts
`status` (`active` or `suspended`) from super admins for other organizations. Every
authenticated request is refused with `403 organization_suspended` while the organization is
suspended and with `401` once the member is deactivated.

Monitoring (ADR 0026). Pushed metric batches hold 1 to 240 intervals from the last 24 hours;
error counts cannot exceed request counts, and latency is sent either as nine bucket counts
(bounds 25, 50, 100, 250, 500, 1000, 2500 and 5000 ms, then +Inf) or as samples scaled to the
request count. Pushing, configuring and acknowledging follow team ownership; reading is
organization-wide. Invalid or non-allowlisted monitoring URLs return
`422 monitor_url_not_allowed`. Every VeriDeploy process serves Prometheus text at `/metrics`.

## Contract Rules

IDs alone never authorize access. List endpoints paginate and filter. Mutations return resource/version identifiers. Webhooks authenticate issuer and bind repository/workload/digest. Errors distinguish unauthorized, forbidden, conflict, invalid transition, unavailable dependency and failed policy. OpenAPI becomes executable source of truth in Phase 1.

Current `POST /releases` requests require an `Idempotency-Key` of 8 to 128 URL-safe characters. An identical retry returns the original release with `Idempotency-Replayed: true`. Reusing the key for a different request returns `409 idempotency_key_reused`. Keys are isolated by tenant and operation.

`GET /releases` returns one page of the tenant's releases, each with its workload, project and owning team. It is filtered by `state` (`pending` covers evidence-pending and evaluating), `team_id` (a team or `shared`), `workload_id` and a case-insensitive `q`, and sorted by `sort` (`newest`, `oldest`, `status` or `author`). `limit` defaults to 100 and allows at most 500; the filtered total is returned in `X-Total-Count`. `GET /audit-events` pages the same way, with `outcome`, `q`, `action` (an exact action or a family prefix), `actor`, `since` and `order`. The `/stats` endpoints return per-tab counts under the same filters. `GET /inbox` lists rollouts awaiting approval, releases with warnings and recommended rollbacks (one per service), each with `can_act` and a `blocked_reason` (ADR 0027). `GET /releases/{releaseId}` includes evidence and versioned decisions for portal inspection.

Bearer tokens must provide valid `iss`, `aud`, `exp`, `sub`, `tenant_id` and `role` claims. Viewer identities are read-only. CI identities can submit releases and evidence but cannot modify the project or workload registry.

`POST /releases/{releaseId}/evaluation-jobs` accepts evaluation work with `202`; `GET /jobs/{jobId}` returns tenant-scoped queued, running, succeeded or failed state. Failures expose stable codes rather than internal exception text.
