# API Resource Contract

Base path: `/api/v1`. JSON APIs use OIDC bearer identity, tenant context derived from authorized membership, correlation IDs, idempotency keys for mutations and RFC 9457-style problem responses.

The resource list below is the target contract. The current Phase 1 implementation accepts validated bearer tokens, with `X-Tenant-ID` and `X-Actor-ID` available only in development mode. It exposes `/projects`, `/workloads`, `/releases`, release evidence/evaluation/detail, and `/audit-events` beneath the base path.

## Resources

- `GET /me`, `GET /tenants`, `GET /tenants/{tenantId}/members`
- `GET|POST /tenants/{tenantId}/projects`
- `GET|POST /tenants/{tenantId}/workloads`
- `GET|POST /tenants/{tenantId}/releases`
- `GET /tenants/{tenantId}/releases/{releaseId}`
- `POST /.../releases/{releaseId}/evidence`
- `POST /.../releases/{releaseId}/evaluations`
- `GET /.../releases/{releaseId}/decisions`
- `POST /.../decisions/{decisionId}/approvals`
- `POST /.../releases/{releaseId}/deployments`
- `GET /.../deployments/{deploymentId}`
- `POST /.../deployments/{deploymentId}/verification-results`
- `GET /tenants/{tenantId}/policies`
- `GET /tenants/{tenantId}/audit-events`
- `GET /.../releases/{releaseId}/evidence-bundle`
- `GET /health/live`, `GET /health/ready`, `GET /metrics`

## Contract Rules

IDs alone never authorize access. List endpoints paginate and filter. Mutations return resource/version identifiers. Webhooks authenticate issuer and bind repository/workload/digest. Errors distinguish unauthorized, forbidden, conflict, invalid transition, unavailable dependency and failed policy. OpenAPI becomes executable source of truth in Phase 1.

Current `POST /releases` requests require an `Idempotency-Key` of 8 to 128 URL-safe characters. An identical retry returns the original release with `Idempotency-Replayed: true`. Reusing the key for a different request returns `409 idempotency_key_reused`. Keys are isolated by tenant and operation.

Current `GET /releases` returns the authenticated tenant's release cases newest first. `GET /releases/{releaseId}` includes evidence and versioned decisions for portal inspection.

Bearer tokens must provide valid `iss`, `aud`, `exp`, `sub`, `tenant_id` and `role` claims. Viewer identities are read-only. CI identities can submit releases and evidence but cannot modify the project or workload registry.

`POST /releases/{releaseId}/evaluation-jobs` accepts evaluation work with `202`; `GET /jobs/{jobId}` returns tenant-scoped queued, running, succeeded or failed state. Failures expose stable codes rather than internal exception text.
